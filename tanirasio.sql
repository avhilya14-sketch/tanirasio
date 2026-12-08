CREATE DATABASE IF NOT EXISTS db_tanirasio
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE db_tanirasio;

-- 1. Tabel USER
CREATE TABLE IF NOT EXISTS `USER` (
    id_user INT AUTO_INCREMENT PRIMARY KEY,
    nama VARCHAR(100) NOT NULL,
    email VARCHAR(100) UNIQUE,
    no_hp VARCHAR(20),
    password VARCHAR(255) NOT NULL,
    dibuat_pada TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 2. Tabel PETANI
CREATE TABLE IF NOT EXISTS PETANI (
    id_petani INT AUTO_INCREMENT PRIMARY KEY,
    id_user INT NOT NULL,
    nama_lengkap VARCHAR(100) NOT NULL,
    lokasi VARCHAR(150),
    luas_lahan DECIMAL(10,2),
    dibuat_pada TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_petani_user
        FOREIGN KEY (id_user)
        REFERENCES `USER`(id_user)
        ON DELETE CASCADE
) ENGINE=InnoDB;

-- 3. Tabel PENGELUARAN
CREATE TABLE IF NOT EXISTS PENGELUARAN (
    id_pengeluaran INT AUTO_INCREMENT PRIMARY KEY,
    id_petani INT NOT NULL,
    tanggal DATE NOT NULL,
    kategori VARCHAR(50) NOT NULL,
    nama_keterangan VARCHAR(255),
    jumlah_biaya DECIMAL(14,2) NOT NULL,
    metode_pembayaran VARCHAR(50),
    dibuat_pada TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_pengeluaran_petani
        FOREIGN KEY (id_petani)
        REFERENCES PETANI(id_petani)
        ON DELETE CASCADE
) ENGINE=InnoDB;

-- 4. Tabel PANEN
CREATE TABLE IF NOT EXISTS PANEN (
    id_panen INT AUTO_INCREMENT PRIMARY KEY,
    id_petani INT NOT NULL,
    tanggal_panen DATE NOT NULL,
    varietas_padi VARCHAR(100),
    jumlah_panen_kg DECIMAL(12,2) NOT NULL,
    harga_per_kg DECIMAL(14,2) NOT NULL,
    dibuat_pada TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_panen_petani
        FOREIGN KEY (id_petani)
        REFERENCES PETANI(id_petani)
        ON DELETE CASCADE
) ENGINE=InnoDB;

-- 5. Tabel RINGKASAN_KEUANGAN
CREATE TABLE IF NOT EXISTS RINGKASAN_KEUANGAN (
    id_ringkasan INT AUTO_INCREMENT PRIMARY KEY,
    id_petani INT NOT NULL,
    periode_bulan DATE NOT NULL,
    total_modal DECIMAL(14,2) NOT NULL DEFAULT 0.00,
    total_pendapatan DECIMAL(14,2) NOT NULL DEFAULT 0.00,
    laba_bersih DECIMAL(14,2) NOT NULL DEFAULT 0.00,
    diperbarui_pada TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_ringkasan_petani
        FOREIGN KEY (id_petani)
        REFERENCES PETANI(id_petani)
        ON DELETE CASCADE,
    CONSTRAINT uq_ringkasan_petani_periode
        UNIQUE (id_petani, periode_bulan)
) ENGINE=InnoDB;