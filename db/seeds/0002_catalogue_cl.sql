-- Chilean catalogue: versions for the 6 MVP launch models (names/specs only, no prices).
-- Development catalogue aligned with the synthetic market; production versions are
-- curated from SII tables, importer sites and listing text (see docs/04).
BEGIN;
INSERT INTO versions (model_id, country_code, name, trim_level, engine_cc, fuel, transmission, drivetrain, year_from)
SELECT mo.id, 'CL', x.vname, x.trim, x.cc, x.fuel::fuel_kind, x.trans::transmission_kind, x.drive::drivetrain_kind, 2015
FROM (VALUES
  ('Toyota','RAV4','2.0 LE CVT','base',1987,'gasoline','cvt','fwd'),
  ('Toyota','RAV4','2.5 Hybrid XLE AWD','mid',2487,'hybrid','cvt','awd'),
  ('Toyota','RAV4','2.5 Hybrid Limited AWD','top',2487,'hybrid','cvt','awd'),
  ('Mazda','CX-5','2.0 R 2WD 6MT','base',1998,'gasoline','manual','fwd'),
  ('Mazda','CX-5','2.0 R 2WD 6AT','mid',1998,'gasoline','automatic','fwd'),
  ('Mazda','CX-5','2.5 GT AWD 6AT','top',2488,'gasoline','automatic','awd'),
  ('Hyundai','Tucson','2.0 GL 6MT','base',1999,'gasoline','manual','fwd'),
  ('Hyundai','Tucson','2.0 GLS 6AT','mid',1999,'gasoline','automatic','fwd'),
  ('Hyundai','Tucson','1.6T Limited 4WD 7DCT','top',1598,'gasoline','dct','awd'),
  ('Suzuki','Swift','1.2 GA 5MT','base',1197,'gasoline','manual','fwd'),
  ('Suzuki','Swift','1.2 GLX 5MT','mid',1197,'gasoline','manual','fwd'),
  ('Suzuki','Swift','1.2 GLX CVT Hybrid','top',1197,'hybrid','cvt','fwd'),
  ('Kia','Sportage','2.0 LX 6MT','base',1999,'gasoline','manual','fwd'),
  ('Kia','Sportage','2.0 EX 6AT','mid',1999,'gasoline','automatic','fwd'),
  ('Kia','Sportage','1.6T GT-Line AWD 7DCT','top',1598,'gasoline','dct','awd'),
  ('Toyota','Hilux','2.4 DX 4x2 6MT','base',2393,'diesel','manual','4x2'),
  ('Toyota','Hilux','2.4 SR 4x4 6MT','mid',2393,'diesel','manual','4x4'),
  ('Toyota','Hilux','2.8 SRX 4x4 6AT','top',2755,'diesel','automatic','4x4')
) AS x(make, model, vname, trim, cc, fuel, trans, drive)
JOIN makes ma ON ma.name = x.make
JOIN models mo ON mo.make_id = ma.id AND mo.name = x.model;

INSERT INTO sources (code, name, country_code, access, legal, license_notes, is_synthetic, enabled, may_store_photos) VALUES
  ('demo_a','Fuente demo A','CL','manual','approved','Synthetic. Simulates an official API source.', true, true, false),
  ('demo_b','Fuente demo B','CL','manual','approved','Synthetic. Simulates a licensed feed.', true, true, false),
  ('demo_c','Fuente demo C','CL','manual','approved','Synthetic. Simulates a partner upload.', true, true, false),
  ('dealer_csv','Carga CSV de automotoras','CL','partner_upload','approved','Dealer-provided inventory under contract.', false, true, false),
  ('mercadolibre_cl','Mercado Libre Chile','CL','official_api','pending_review','Verify API scope, storage and display terms before enabling.', false, false, false);
UPDATE sources SET enabled = false WHERE code = 'demo_synthetic';   -- superseded by demo_a/b/c
COMMIT;
