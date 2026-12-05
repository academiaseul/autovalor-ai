# 7. UX/UI design

**Interactive high-fidelity prototype:** `prototype/index.html` (published as the *AutoValor AI* artifact). It runs on 780 synthetic listings valued by the real `stat-comps-v1` engine and contains every required screen (A–F) plus the data-quality admin and plans pages.

## 7.1 Design direction

- **Concept: a market quote screen for cars.** Each car reads like a security: asking price vs. fair value, the spread (deviation), the range, and the confidence. Inspired by Bloomberg and TradingView for density and precision, CarGurus for deal labelling, and fintech apps for calm, trustworthy surfaces.
- **Type:** Inter Tight (titles, figures) + Inter (text), with tabular figures for every price.
- **Colour:** white / graphite night mode, steel header band, **cobalt** for data and the estimate, **green** for below market, **red** for above market or risk, amber for "declared, not verified". Colour is never the only signal: chips always include text.
- **Language:** Chilean Spanish ("auto", "automotora", "revisión técnica", "permiso de circulación", "dueños", "$13.950.000"). Numbers use `es-CL` formatting (dot thousands, comma decimals).
- **Headlines state the finding** ("Toyota RAV4: mediana de precio publicado sube 1,2 % en 12 meses"; "Automotora Demo 33: 3 de 9 autos publicados sobre el mercado").

## 7.2 Core components

| Component | Purpose |
|---|---|
| **RangeBar** | P10–P90 band, P25–P75 band, estimate tick, asking-price marker, labels. Used on the vehicle page and in reports. |
| **DeviationChip** | "−13,3 % bajo mercado" / "+4,4 % sobre mercado" / "en línea" |
| **ScoreDial** | 0–100 ring coloured by band; label next to it ("Oportunidad atractiva") |
| **ProvenanceBadge** | Verificado / Declarado por vendedor / Inferido / No disponible |
| **RiskFlag** | Red (fraud signal), amber (unverified or expired), green (no signals) |
| **ComparableTable** | Each comparable with its year, km and version adjustment factors, adjusted price and weight: "show your work" |
| **ToolChips** | Under every assistant answer: which system tools grounded it |

## 7.3 Screens

| Screen | Key content | Mobile behaviour |
|---|---|---|
| **A · Mercado** | Finding headline; 6 KPIs (unique active cars, median price, new in 7 days, price cuts, opportunities, risk listings); 12-month median price chart with model switcher; best opportunities; biggest price cuts; recently added; brands; activity by region | KPIs wrap 2 per row; chart drops alternate ticks and end labels |
| **B · Buscar** | 10 filters (model, years, budget, km, owners, fuel, transmission, region, seller, min score), sort, "create alert"; cards with asking, estimate, deviation, km, owners + provenance, location, seller type, sources ("1 auto, 2 avisos"), score, compare toggle | Filters collapse behind a "Filtros" button; results come first |
| **C · Vehículo** | Photo (if licensed); asking vs. estimate; RangeBar; confidence and comparable count; AI summary; score breakdown by component with weights; separate fraud risk; risk indicators; negotiation range; price history chart; 3-year depreciation forecast with band; specs with provenance; comparables table | Single column: title, picture, price block, actions |
| **D · Comparar** | Up to 5 cars; price, estimate, deviation, score, year, km, owners, 3-year resale, annual depreciation, fuel cost, annual cost, confidence, fraud risk; best value per row highlighted; editable assumptions (km/year, fuel prices) | Table scrolls horizontally; first column stays readable |
| **E · Asistente** | Suggested questions (the 6 in the brief + URL example); grounded answers with tables and links to listings; tool chips; URL policy for unauthorised domains | Full-height chat |
| **F · Automotora** | Finding headline; stock KPIs (units, market value, gross margin, median days, turnover); inventory table with market price, recommended price, margin and competitors; aging buckets; acquisition opportunities; CSV copy and Excel / report export | Tables scroll; KPIs wrap |
| **Calidad de datos** | Connectors (access type, status, last run, rejected %, version match %, owners coverage, duration); automated checks with thresholds; provenance mix; valuation model metrics | — |
| **Planes** | 5 plans with limits; checkout through Flow / Mercado Pago | Cards stack |

## 7.4 Key flows

1. **"¿Está a buen precio?"**: search → card shows the deviation → vehicle page → RangeBar + AI summary → "¿Cuánto ofrecer?" → negotiation range → buy report (CLP 2.990) for the full history check.
2. **Seller pricing**: assistant or `/valuations` form → estimate + range → "publica entre X y Y para vender en ~N días" (Phase 2, needs time-to-sell model).
3. **Dealer morning routine**: dashboard → over-market and aging units → accept the recommended price (pushes to the DMS in Phase 3) → review acquisition opportunities → alert set for wanted models.

## 7.5 Accessibility & content rules

WCAG AA contrast in both themes; 44 px targets; visible focus; 16 px inputs (no iOS zoom); charts have text equivalents (headline + figures); reduced-motion respected. No dark patterns in upsells; the free tier always shows the estimate and the deviation.

## 7.6 From prototype to production

The prototype is a design artefact in vanilla JS. Production rebuilds it in **Next.js (App Router) + TypeScript + Tailwind**, using the same tokens as a Tailwind theme. Components become React components with Storybook; data comes from the generated API client. Server components handle SEO pages (`/autos/toyota/rav4/2019`: market pages are a major acquisition channel).
