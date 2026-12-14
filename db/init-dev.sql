-- Base DEV : table + liens de demonstration
CREATE TABLE IF NOT EXISTS links (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    code       VARCHAR(10)   NOT NULL UNIQUE,
    url        VARCHAR(2048) NOT NULL,
    clicks     INT NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO links (code, url, clicks) VALUES
    ('docker', 'https://docs.docker.com', 3),
    ('flask',  'https://flask.palletsprojects.com', 1),
    ('mysql',  'https://dev.mysql.com/doc/', 0);
