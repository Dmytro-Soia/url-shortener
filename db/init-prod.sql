-- Base PROD : seulement la table, aucune donnee de test
CREATE TABLE IF NOT EXISTS links (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    code       VARCHAR(10)   NOT NULL UNIQUE,
    url        VARCHAR(2048) NOT NULL,
    clicks     INT NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
