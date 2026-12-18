"""SQLite 存储：学习记录与错题持久化。"""
import os
import sqlite3

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "storage", "studymate.db")


def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS runs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        goal TEXT, steps INTEGER, correct INTEGER, total INTEGER,
        passed INTEGER, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP)""")
    c.execute("""CREATE TABLE IF NOT EXISTS wrong_points (
        id INTEGER PRIMARY KEY AUTOINCREMENT, point TEXT, goal TEXT,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP)""")
    conn.commit()
    conn.close()


def save_run(goal, steps, correct, total, passed):
    init_db()
    conn = sqlite3.connect(DB_PATH)
    conn.execute("INSERT INTO runs(goal,steps,correct,total,passed) VALUES(?,?,?,?,?)",
                 (goal, steps, correct, total, 1 if passed else 0))
    conn.commit()
    conn.close()


def save_wrong_point(point, goal):
    init_db()
    conn = sqlite3.connect(DB_PATH)
    conn.execute("INSERT INTO wrong_points(point,goal) VALUES(?,?)", (point, goal))
    conn.commit()
    conn.close()
