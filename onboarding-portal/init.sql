USE `web-db`;

DROP TABLE IF EXISTS sessions;
DROP TABLE IF EXISTS events;
DROP TABLE IF EXISTS users;

CREATE TABLE sessions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    event_type VARCHAR(255) DEFAULT 'Session' CHECK (event_type = 'Session'),
    session_id VARCHAR(36) NOT NULL,
    environment VARCHAR(255),
    start_time DATETIME,
    email VARCHAR(255)
);


CREATE TABLE events (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_id VARCHAR(36),
    event_type VARCHAR(255),
    event_data TEXT,
    environment VARCHAR(255),
    timestamp DATETIME,
    file_name VARCHAR(255),
    attachment_data LONGBLOB,
    email VARCHAR(255)
);

CREATE TABLE users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_group VARCHAR(50) NOT NULL,
    email VARCHAR(255) NOT NULL,
    UNIQUE KEY unique_email_territory (email, user_group)
);

-- --------------------------------------------------
-- Permissions master table
-- --------------------------------------------------
CREATE TABLE permissions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    permission_name VARCHAR(100) NOT NULL UNIQUE,
    description VARCHAR(255)
);

-- --------------------------------------------------
-- User ↔ permission mapping table
-- --------------------------------------------------
CREATE TABLE user_permissions (
    user_id INT NOT NULL,
    permission_id INT NOT NULL,

    PRIMARY KEY (user_id, permission_id),

    CONSTRAINT fk_up_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE CASCADE,

    CONSTRAINT fk_up_permission
        FOREIGN KEY (permission_id) REFERENCES permissions(id)
        ON DELETE CASCADE
);


INSERT INTO users (user_group, email)
VALUES ('admin_users', 'ryan.burleigh@payprop.co.uk');


INSERT IGNORE INTO users (email, user_group)
VALUES ('james.hughes@payprop.co.uk', 'uk_users');



