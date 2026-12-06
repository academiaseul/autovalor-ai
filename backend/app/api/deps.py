"""Auth dependencies. Users authenticate with Supabase Auth; the API verifies the JWT
(HS256 project secret, AV_JWT_SECRET) and maps `sub` to a row in `users`."""
from __future__ import annotations

import os
import uuid

import jwt
import psycopg
from fastapi import Depends, Header, HTTPException

from app.core.config import DEV_ADMIN_TOKEN, get_settings
from app.core.db import get_conn


def current_user(authorization: str | None = Header(None), conn=Depends(get_conn)) -> dict:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "missing bearer token")
    try:
        claims = jwt.decode(authorization[7:], get_settings().jwt_secret, algorithms=["HS256"],
                            audience=get_settings().jwt_audience)
    except jwt.PyJWTError as e:
        raise HTTPException(401, f"invalid token: {e}")
    try:
        uuid.UUID(str(claims.get("sub")))
    except ValueError:
        raise HTTPException(401, "invalid token subject")
    try:
        user = conn.execute("""
        INSERT INTO users (auth_user_id, email) VALUES (%s, %s)
        ON CONFLICT (auth_user_id) DO UPDATE SET email = EXCLUDED.email
        RETURNING id, email, locale, country_code""", (claims["sub"], claims.get("email", f"{claims['sub']}@unknown"))).fetchone()
    except psycopg.errors.UniqueViolation:
        conn.rollback()
        raise HTTPException(409, "email already linked to another account")
    conn.execute("SELECT set_config('app.user_id', %s, true)", (str(user["id"]),))   # row-level security
    return user


def org_member(org_id: str, user=Depends(current_user), conn=Depends(get_conn), roles=("owner", "admin", "analyst", "viewer")):
    m = conn.execute("SELECT role FROM memberships WHERE user_id = %s AND org_id = %s", (user["id"], org_id)).fetchone()
    if not m or m["role"] not in roles:
        raise HTTPException(403, "not a member of this organisation")
    return {"user": user, "role": m["role"], "org_id": org_id}


def staff(x_admin_token: str | None = Header(None)):
    token = get_settings().admin_token
    if token == DEV_ADMIN_TOKEN and os.environ.get("VERCEL"):      # never accept the public dev token when hosted
        raise HTTPException(403, "staff endpoints disabled: set AV_ADMIN_TOKEN")
    if x_admin_token != token:
        raise HTTPException(403, "staff only")
