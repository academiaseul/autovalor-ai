-- Reference data for Chile + MVP model catalogue + demo source.
-- Catalogue rows are structural (names only). No market prices are seeded here.
BEGIN;

INSERT INTO currencies (code, name, minor_units) VALUES
  ('CLP','Peso chileno',0), ('USD','Dólar estadounidense',2), ('PEN','Sol peruano',2),
  ('COP','Peso colombiano',0), ('MXN','Peso mexicano',2), ('ARS','Peso argentino',2),
  ('CLF','Unidad de Fomento',4);

INSERT INTO countries (code, name, currency_code, default_locale, timezone, plate_regex, active) VALUES
  ('CL','Chile','CLP','es-CL','America/Santiago','^([A-Z]{4}[0-9]{2}|[A-Z]{2}[0-9]{4})$', true),
  ('PE','Perú','PEN','es-PE','America/Lima',NULL,false),
  ('CO','Colombia','COP','es-CO','America/Bogota',NULL,false),
  ('MX','México','MXN','es-MX','America/Mexico_City',NULL,false);

INSERT INTO regions (country_code, code, name, sort_order) VALUES
  ('CL','XV','Arica y Parinacota',1), ('CL','I','Tarapacá',2), ('CL','II','Antofagasta',3),
  ('CL','III','Atacama',4), ('CL','IV','Coquimbo',5), ('CL','V','Valparaíso',6),
  ('CL','RM','Metropolitana de Santiago',7), ('CL','VI','O''Higgins',8), ('CL','VII','Maule',9),
  ('CL','XVI','Ñuble',10), ('CL','VIII','Biobío',11), ('CL','IX','La Araucanía',12),
  ('CL','XIV','Los Ríos',13), ('CL','X','Los Lagos',14), ('CL','XI','Aysén',15),
  ('CL','XII','Magallanes',16);

INSERT INTO makes (name, slug) VALUES
  ('Toyota','toyota'), ('Mazda','mazda'), ('Hyundai','hyundai'),
  ('Suzuki','suzuki'), ('Kia','kia');

INSERT INTO make_aliases (alias, make_id)
SELECT lower(name), id FROM makes;

INSERT INTO models (make_id, name, slug, body, segment)
SELECT m.id, x.name, x.slug, x.body::body_kind, x.segment
FROM (VALUES
  ('toyota','RAV4','rav4','suv','SUV-C'),
  ('toyota','Hilux','hilux','pickup','pickup-mid'),
  ('mazda','CX-5','cx-5','suv','SUV-C'),
  ('hyundai','Tucson','tucson','suv','SUV-C'),
  ('suzuki','Swift','swift','hatchback','B-hatch'),
  ('kia','Sportage','sportage','suv','SUV-C')
) AS x(make_slug, name, slug, body, segment)
JOIN makes m ON m.slug = x.make_slug;

INSERT INTO model_aliases (alias, model_id)
SELECT lower(replace(name,'-','')), id FROM models
UNION SELECT lower(name), id FROM models WHERE name LIKE '%-%';

INSERT INTO sources (code, name, country_code, access, legal, license_notes, is_synthetic, enabled, may_store_photos)
VALUES ('demo_synthetic','Datos sintéticos de demostración','CL','manual','approved',
        'Generated data for development. Never shown as real market data.', true, true, true);

INSERT INTO valuation_models (code, kind, params) VALUES
  ('stat-comps-v1','statistical',
   '{"year_window":2,"km_scale":30000,"recency_days":60,"default_annual_dep":0.085,"default_km_rate_10k":0.012}');

INSERT INTO plans (code, name, audience, billing, price, currency_code, limits, features) VALUES
  ('free','Gratis','individual','free',0,'CLP',
   '{"valuations_per_day":3,"alerts":1,"assistant_msgs_per_day":5,"compare_max":2}', '{search,basic_valuation}'),
  ('report_single','Informe individual','individual','one_off',2990,'CLP',
   '{"reports":1}', '{pdf_report,comparables,negotiation_range}'),
  ('buyer_pro','Comprador Pro','individual','monthly',4990,'CLP',
   '{"valuations_per_day":50,"alerts":10,"assistant_msgs_per_day":100,"compare_max":5,"reports_per_month":5}',
   '{search,full_valuation,alerts,compare,assistant,reports}'),
  ('dealer_pro','Automotora Pro','organization','monthly',49990,'CLP',
   '{"seats":3,"inventory_items":150,"exports_per_month":100,"alerts":50,"assistant_msgs_per_day":300}',
   '{dealer_dashboard,inventory_valuation,competitor_pricing,exports,acquisition_opportunities}'),
  ('enterprise','Enterprise','organization','custom',199990,'CLP',
   '{"seats":20,"inventory_items":5000,"api_calls_per_month":20000}', '{all,sso,sla,api}'),
  ('api','API (por uso)','organization','usage',0,'CLP',
   '{"rate_per_min":60}', '{api}');

COMMIT;
