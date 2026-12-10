-- =====================================================================
-- Staging area (raw landing zone) - MySQL 8.4
-- Holds BDNS grants exactly as the API returned them (no cleaning),
-- loaded by scripts/cargar_staging_bdns.py. Pentaho reads from here
-- (requirement "conectar con una base de datos"), cleans and loads apd_dw.
-- Natural persons are never stored (legal notice of BDNS).
-- =====================================================================

DROP SCHEMA IF EXISTS `apd_staging`;
CREATE SCHEMA `apd_staging` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE `apd_staging`;

CREATE TABLE `stg_bdns_concesion` (
  `id`                   BIGINT UNSIGNED NOT NULL,
  `cod_concesion`        VARCHAR(20)   NOT NULL,
  `fecha_concesion`      VARCHAR(10)   NULL COMMENT 'raw text YYYY-MM-DD',
  `beneficiario`         VARCHAR(300)  NULL COMMENT 'raw "NIF NAME" in one field',
  `instrumento`          VARCHAR(80)   NULL,
  `importe`              DECIMAL(15,2) NULL,
  `ayuda_equivalente`    DECIMAL(15,2) NULL,
  `numero_convocatoria`  VARCHAR(20)   NULL,
  `id_convocatoria`      INT UNSIGNED  NULL,
  `convocatoria`         VARCHAR(300)  NULL,
  `nivel1`               VARCHAR(20)   NULL,
  `nivel2`               VARCHAR(150)  NULL,
  `nivel3`               VARCHAR(150)  NULL,
  `fecha_alta`           VARCHAR(10)   NULL,
  `fecha_extraccion`     DATE          NOT NULL COMMENT 'snapshot date of the page (lineage)',
  `fichero_origen`       VARCHAR(40)   NOT NULL COMMENT 'day/page file it came from (lineage)',
  -- Raw data keeps duplicates: the same grant can arrive in two pages because
  -- BDNS changed between the two download sessions (16/10 and 04/11/2026).
  -- Pentaho removes them (newest extraction first, thanks to the DESC part).
  PRIMARY KEY (`id`, `fecha_extraccion` DESC, `fichero_origen`)
) ENGINE = InnoDB;
