CREATE DATABASE IF NOT EXISTS trivia;

USE trivia;

CREATE TABLE IF NOT EXISTS Users (
	user_name           VARCHAR(320)  NOT NULL,
	correct_answers INT NOT NULL,
	PRIMARY KEY (user_name)
);
CREATE TABLE IF NOT EXISTS Questions (
	id INT NOT NULL auto_increment,
	question           VARCHAR(320)  NOT NULL,
	correct_answer   VARCHAR(320)  NOT NULL,
	wrong_answer1    VARCHAR(320)  NOT NULL,
	wrong_answer2    VARCHAR(320)  NOT NULL,
	PRIMARY KEY (id),
    UNIQUE KEY unique_question (question)
);
CREATE TABLE IF NOT EXISTS User_question_answers (
	user_name VARCHAR(320)  NOT NULL,
	id INT NOT NULL,
	PRIMARY KEY (user_name, id)
);
CREATE TABLE IF NOT EXISTS Meta (
	key_ VARCHAR(64) PRIMARY KEY,
	value_ VARCHAR(64) NOT NULL
);
INSERT IGNORE INTO Meta (key_, value_) VALUES ('phase', 'idle');