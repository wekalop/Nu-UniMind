CREATE DATABASE IF NOT EXISTS UniversityDB;
USE UniversityDB;


-- 1. Programs
CREATE TABLE Programs (
    Program_ID INT AUTO_INCREMENT PRIMARY KEY,
    Name VARCHAR(150) NOT NULL,
    Total_Credits INT NOT NULL 
);


-- 2. Curricula
CREATE TABLE Curricula (
    Curricula_ID INT AUTO_INCREMENT PRIMARY KEY,
    Program_ID INT NOT NULL,
    Version VARCHAR(20) NOT NULL,
    Effective_From DATE NOT NULL,

    FOREIGN KEY (Program_ID)
        REFERENCES Programs(Program_ID)
);


-- 3. Requirements
CREATE TABLE Requirements (
    Requirements_ID INT AUTO_INCREMENT PRIMARY KEY,
    Curricula_ID INT NOT NULL,
    Name VARCHAR(150) NOT NULL,
    Min_Credits INT NOT NULL,

    FOREIGN KEY (Curricula_ID)
        REFERENCES Curricula(Curricula_ID)
);


-- 4. Courses
CREATE TABLE Courses (
    Course_ID INT AUTO_INCREMENT PRIMARY KEY,
    Code VARCHAR(30) NOT NULL UNIQUE,
    Title VARCHAR(200) NOT NULL,
    Credits INT NOT NULL
);


-- 5. Curriculum_courses
CREATE TABLE Curriculum_courses (
    Requirements_ID INT NOT NULL,
    Course_ID INT NOT NULL,

    PRIMARY KEY (Requirements_ID, Course_ID),

    FOREIGN KEY (Requirements_ID)
        REFERENCES Requirements(Requirements_ID),

    FOREIGN KEY (Course_ID)
        REFERENCES Courses(Course_ID)
);


-- 6. Course_prerequisites
CREATE TABLE Course_prerequisites (
    Course_ID INT NOT NULL,
    Prerequisite_ID INT NOT NULL,

    PRIMARY KEY (Course_ID, Prerequisite_ID),

    FOREIGN KEY (Course_ID)
        REFERENCES Courses(Course_ID),

    FOREIGN KEY (Prerequisite_ID)
        REFERENCES Courses(Course_ID),

    CHECK (Course_ID <> Prerequisite_ID) -- a course can't be it's own prereq.
);


-- 7. Students
CREATE TABLE Students (
    Student_ID VARCHAR(30) PRIMARY KEY,
    Student_Name VARCHAR(150) NOT NULL,
    Curricula_ID INT NOT NULL,
    Is_Synthetic BOOLEAN NOT NULL DEFAULT FALSE,
    Created_At DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (Curricula_ID)
        REFERENCES Curricula(Curricula_ID)
);


-- 8. Student_Credentials
CREATE TABLE Student_Credentials (
    Student_ID VARCHAR(30) PRIMARY KEY,
    Email VARCHAR(255) NOT NULL UNIQUE,
    Password_Hash VARCHAR(255) NOT NULL,

    FOREIGN KEY (Student_ID)
        REFERENCES Students(Student_ID)
);


-- 9. Enrollments
CREATE TABLE Enrollments (
    Enrollment_ID INT AUTO_INCREMENT PRIMARY KEY,
    Student_ID VARCHAR(30) NOT NULL,
    Course_ID INT NOT NULL,
    Term VARCHAR(30) NOT NULL,
    Grade VARCHAR(10) NULL,
    Status VARCHAR(20) NOT NULL,

    UNIQUE (Student_ID, Course_ID, Term),

    CHECK (Status IN ('completed', 'in_progress', 'withdrawn')),

    FOREIGN KEY (Student_ID)
        REFERENCES Students(Student_ID),

    FOREIGN KEY (Course_ID)
        REFERENCES Courses(Course_ID)
);


-- 10. Conversations
CREATE TABLE Conversations (
    Conversation_ID INT AUTO_INCREMENT PRIMARY KEY,
    Student_ID VARCHAR(30) NOT NULL,
    Mode VARCHAR(20) NOT NULL,
    Title VARCHAR(200),
    Created_At DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CHECK (Mode IN ('academic', 'docs')),

    FOREIGN KEY (Student_ID)
        REFERENCES Students(Student_ID)
);


-- 11. Messages
CREATE TABLE Messages (
    Messages_ID INT AUTO_INCREMENT PRIMARY KEY,
    Conversation_ID INT NOT NULL,
    Role VARCHAR(20) NOT NULL,
    Content TEXT NOT NULL,
    Sources JSON,
    Created_At DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CHECK (Role IN ('user', 'assistant')),

    FOREIGN KEY (Conversation_ID)
        REFERENCES Conversations(Conversation_ID)
        ON DELETE CASCADE
);


SHOW TABLES;