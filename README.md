# BudgetTracker – Smart Student Expense & Earnings Manager

A full-stack web application designed to help students manage daily expenses, track earnings, monitor savings goals, and optimize their financial decisions using **Data Structures and Algorithms (DAA)**.

Built using FastAPI, Python, SQLite, and Vanilla JavaScript, BudgetTracker combines financial management with algorithm-driven analytics in a modern dark-mode interface.

---

## 1. Introduction

**BudgetTracker** is a secure and intelligent expense management application that helps students maintain control over their finances.

The application provides expense tracking, earnings management, savings goals, bill scheduling, interactive analytics, and natural-language financial summaries.

It incorporates several Data Structures and Algorithms to perform efficient financial analysis and optimization.

### Key Features

- Expense and earnings tracking.
- Interactive financial analytics and charts.
- Monthly spending limits.
- Savings goal optimization.
- Bill scheduling and penalty management.
- Duplicate expense detection.
- Natural-language financial summaries.
- Secure authentication using JWT and Bcrypt.
- Admin and user role management.
- PDF report generation.

---

## 2. Technology Stack

| Component      | Technologies                        |
| -------------- | ----------------------------------- |
| Backend        | Python 3.9+, FastAPI, Uvicorn       |
| Database       | SQLite3                             |
| Authentication | PyJWT, Bcrypt, OAuth2 Bearer Tokens |
| Frontend       | HTML5, CSS3, Vanilla JavaScript     |
| Analytics      | Chart.js                            |
| PDF Reports    | HTML2PDF                            |
| Testing        | Pytest                              |

---

## 3. System Architecture

The application follows a standard **Client–Server Architecture** consisting of three major components.

### Frontend (Client)

Built using HTML, CSS, and Vanilla JavaScript. It runs in the user's browser and communicates with the backend through RESTful API calls using the Fetch API.

It handles UI rendering, pagination, sorting, state management, and chart generation.

### Backend (Server)

Built using FastAPI, the backend acts as the application layer. It handles API routing, request validation using Pydantic, business logic, authentication, and DAA algorithm execution.

### Database (SQLite)

The application uses a lightweight, file-based relational database stored at `data/tracker.db`.

It maintains persistent information related to users, expenses, earnings, categories, savings goals, and bills.

---

## 4. Database Schema

The SQLite database consists of normalized tables designed to maintain data integrity.

| Table        | Description                                                                   |
| ------------ | ----------------------------------------------------------------------------- |
| `users`      | User ID, username, password hash, role, bio, avatar URL, and blocked status   |
| `categories` | Category ID, name, color, and monthly spending limit                          |
| `expenses`   | Expense ID, user ID, category ID, amount, date, description, and payment mode |
| `earnings`   | Earnings ID, user ID, amount, source, and date                                |
| `goals`      | Goal ID, user ID, name, cost, and priority                                    |
| `bills`      | Bill ID, user ID, name, amount, deadline, and penalty                         |

**Note:** Monetary values are stored in paise to maintain precision.

---

## 5. API Documentation

The backend exposes more than 20 RESTful API endpoints.

### 5.1 Authentication

| Method | Endpoint           | Description                                           |
| ------ | ------------------ | ----------------------------------------------------- |
| POST   | `/login`           | Authenticates users and returns a JWT token           |
| GET    | `/api/auth/verify` | Checks whether a user is blocked by the administrator |

### 5.2 Expenses and Earnings

| Method | Endpoint         | Description                                           |
| ------ | ---------------- | ----------------------------------------------------- |
| GET    | `/expenses`      | Retrieves expenses with sorting and filtering support |
| POST   | `/expenses`      | Creates a new expense record                          |
| GET    | `/earnings`      | Retrieves earnings for a user                         |
| POST   | `/earnings`      | Records a new earning                                 |
| POST   | `/earnings/undo` | Triggers the undo stack for earnings                  |

The expense retrieval endpoint supports parameters such as `user_id`, `role`, `sort_by`, `order`, and `algo`.

Available sorting algorithms include Merge Sort, Quick Sort, Heap Sort, and Insertion Sort.

### 5.3 Analytics and DAA Endpoints

| Method | Endpoint                       | Algorithm / Function                           |
| ------ | ------------------------------ | ---------------------------------------------- |
| GET    | `/analytics/median`            | Quickselect for median expense                 |
| GET    | `/analytics/streak`            | Maximum Sum Subarray for overspending streak   |
| GET    | `/analytics/dominant-category` | Boyer-Moore Majority Vote                      |
| GET    | `/analytics/duplicates`        | Closest Pair of Points for duplicate detection |
| GET    | `/summary/natural`             | Generates natural-language financial summaries |

---

## 6. Data Structures and Algorithms Implemented

One of the major objectives of BudgetTracker is the practical implementation of Data Structures and Algorithms in a real-world financial management application.

### 6.1 Randomized Quickselect – Median Expense

Quickselect is used to calculate the median expense without sorting the entire dataset.

It selects a random pivot, partitions the array, and recursively searches only the portion containing the median.

- **Average Time Complexity:** O(N)
- **Application:** Identifying the median spending amount.

### 6.2 Kadane's Algorithm – Worst Overspending Streak

Kadane's Algorithm calculates the maximum contiguous sum of daily expenses.

It maintains a running sum and updates the maximum whenever a larger sum is encountered.

The algorithm also helps identify the start and end dates of the worst financial streak.

- **Time Complexity:** O(N)
- **Application:** Detecting periods of excessive spending.

### 6.3 Boyer-Moore Majority Vote – Dominant Category

The Boyer-Moore Majority Vote algorithm maintains a candidate and a counter to identify a dominant category.

It increments the counter when the current category matches the candidate and decrements it otherwise.

- **Time Complexity:** O(N)
- **Space Complexity:** O(1)
- **Application:** Identifying dominant spending categories.

### 6.4 Closest Pair of Points – Duplicate Expense Detection

Each expense is represented as a coordinate:

`(amount, date_timestamp)`

The Divide and Conquer approach is used to identify suspiciously similar expenses.

The process involves:

1. Sorting points by their X coordinate.
2. Dividing the dataset into two halves.
3. Recursively finding the minimum distance in both halves.
4. Checking the strip around the dividing line.

- **Time Complexity:** O(N log N)
- **Application:** Detecting potentially duplicated transactions.

### 6.5 Fractional Knapsack – Savings Goal Optimizer

The Fractional Knapsack algorithm helps optimize savings across multiple financial goals.

It sorts goals according to their value-to-weight ratio, calculated using priority divided by cost.

Higher-ratio goals receive priority, and partial funding is allowed when a goal cannot be fully funded.

- **Time Complexity:** O(N log N)
- **Application:** Optimizing available savings across multiple goals.

### 6.6 Job Sequencing with Deadlines – Bill Scheduling

This greedy algorithm schedules bills to maximize the penalties avoided.

Bills are sorted in descending order of penalty, and each bill is assigned to the latest available slot before its deadline.

- **Time Complexity:** O(N log N)
- **Application:** Prioritizing bill payments based on penalties.

### 6.7 Huffman Coding – Expense Log Compression

Huffman Coding compresses expense descriptions by assigning shorter binary codes to frequently occurring characters.

It constructs a Huffman tree based on character frequencies and generates optimal prefix-free codes.

- **Time Complexity:** O(N log N)
- **Application:** Expense log compression.

---

## 7. Security Implementation

Security is an important part of BudgetTracker.

### Password Hashing

Passwords are secured using Bcrypt. The application generates a unique salt for every user using `bcrypt.gensalt()`, helping protect stored passwords against rainbow table attacks.

### JWT Authentication

After successful login, the backend generates a JSON Web Token containing:

- User ID
- Username
- User role

The token is signed using an HMAC-SHA256 secret key.

### Authorization

Protected API routes validate the JWT signature before processing requests.

The backend relies on the cryptographically signed token rather than trusting user-modifiable values stored in the browser's local storage.

---

## 8. Installation and Setup Guide

Follow these steps to run BudgetTracker locally.

### Step 1: Prerequisites

Ensure the following software is installed:

- **Python 3.9 or later:** [https://www.python.org/downloads/](https://www.python.org/downloads/)
- **Git:** [https://git-scm.com/downloads/](https://git-scm.com/downloads/)

For Windows users, ensure that Python is added to the system PATH during installation.

### Step 2: Clone the Repository

Open your terminal and execute:

```bash
git clone https://github.com/YOUR_USERNAME/BudgetTracker.git
cd BudgetTracker
```

Replace `YOUR_USERNAME` with your GitHub username.

### Step 3: Create a Virtual Environment

```bash
python -m venv venv
```

Activate the virtual environment.

**Windows (PowerShell):**

```powershell
.\venv\Scripts\Activate.ps1
```

**Mac/Linux:**

```bash
source venv/bin/activate
```

### Step 4: Install Dependencies

Upgrade pip and install the required packages:

```bash
pip install --upgrade pip
pip install fastapi uvicorn pytest httpx bcrypt pyjwt
```

### Step 5: Initialize the Database

Run the database seeding command:

```bash
python -c "from backend.seed import seed; seed(force=True)"
```

### Step 6: Start the Application

```bash
uvicorn backend.main:app --reload
```

Once the server starts, open your browser and navigate to:

[**http://127.0.0.1:8000**](http://127.0.0.1:8000)

---

## 9. Test Accounts

The following demonstration accounts are provided in the project documentation.

| Role   | Username | Password    |
| ------ | -------- | ----------- |
| Admin  | `admin`  | `admin@123` |
| User 1 | `User_1` | `User_1_1`  |
| User 2 | `User_2` | `User_2_2`  |

These are demonstration credentials. Change or disable default credentials before deploying the application publicly.

---

## 10. Testing

The application includes **207 test cases** covering API functionality, security, and algorithm implementations.

To execute the test suite, run:

```bash
pytest -q
```

The tests help verify the correctness and reliability of the application.

---

## 11. Troubleshooting

### PowerShell Script Execution Disabled

If PowerShell prevents virtual environment activation, execute:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Then activate the virtual environment again.

### Port 8000 Already in Use

If port 8000 is occupied, start the application on another port:

```bash
uvicorn backend.main:app --reload --port 8001
```

### Database Corrupted or Needs Resetting

Re-run the database seeding command:

```bash
python -c "from backend.seed import seed; seed(force=True)"
```

**Warning:** The `force=True` option may reset existing database data. Use it only when you intend to reseed the database.

---

## 12. Project Highlights

| Feature               | Implementation                     |
| --------------------- | ---------------------------------- |
| Expense Management    | FastAPI + SQLite                   |
| Earnings Management   | REST APIs + Undo Stack             |
| Expense Sorting       | Merge, Quick, Heap, Insertion Sort |
| Median Calculation    | Randomized Quickselect             |
| Overspending Analysis | Kadane's Algorithm                 |
| Category Analysis     | Boyer-Moore                        |
| Duplicate Detection   | Closest Pair                       |
| Savings Optimization  | Fractional Knapsack                |
| Bill Scheduling       | Job Sequencing                     |
| Log Compression       | Huffman Coding                     |
| Authentication        | JWT + Bcrypt                       |
| Testing               | Pytest – 207 Test Cases            |

---

## 13. Conclusion

BudgetTracker demonstrates how fundamental Data Structures and Algorithms can be integrated into a practical, full-stack financial management application.

By combining efficient algorithmic techniques with secure backend development, database management, and interactive frontend technologies, the project provides a structured approach to expense tracking, financial analysis, and savings optimization.

The project showcases the practical application of DAA concepts beyond theoretical implementations.

---

**Developed by Atharva Shinde**
