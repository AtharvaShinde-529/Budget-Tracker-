# 📊 BudgetTracker - Smart Student Expense & Earnings Manager

BudgetTracker is a full-stack, secure web application designed to help students manage their daily expenses, track earnings, and optimize their savings using advanced Data Structures and Algorithms (DAA). 

Built with **FastAPI**, **SQLite**, and **Vanilla JavaScript**, the app features a sleek dark-mode UI, interactive charts, natural language summaries, and robust security using JWT and Bcrypt.

## ✨ Key Features

- **🔐 Secure Authentication:** Passwords are hashed using `Bcrypt`, and sessions are secured using `JWT` (JSON Web Tokens). Users cannot bypass the API by tampering with IDs in the browser console.
- **📈 DAA-Powered Analytics:** 
  - Randomized Quickselect for finding the **Median Expense**.
  - Max-Sum Subarray for detecting the **Worst Overspend Streak**.
  - Boyer-Moore Majority Vote to find the **Dominant Category**.
  - Closest Pair Divide & Conquer for detecting **Possible Duplicates**.
- **⚡ Optimiser Tools:** 
  - **Fractional Knapsack** to optimize goal funding based on priority.
  - **Job Sequencing** to schedule bills and avoid penalties.
  - **Huffman Coding** to compress expense logs.
- **💰 Earnings Tracker:** Log your income (stipends, scholarships, freelance, etc.), calculate your net savings rate, and view monthly breakdowns.
- **🗣️ Natural Language Summaries:** Generates personalized, plain-English paragraphs summarizing your financial month (e.g., *"Arjun, this month you spent ₹12,000..."*).
- **📄 Export Data:** Download your expenses as **CSV** or generate a styled **PDF** of your dashboard.
- **📱 Mobile Responsive:** The sidebar and tables adapt gracefully to phone and tablet screens.

## 🛠️ Tech Stack

- **Backend:** Python 3, FastAPI, Uvicorn
- **Database:** SQLite (Raw SQL queries)
- **Security:** PyJWT, Bcrypt
- **Frontend:** HTML5, CSS3, Vanilla JavaScript
- **Libraries:** Chart.js (Analytics), HTML2PDF (Reports)
- **Testing:** Pytest (207 passing tests)

## 🚀 Getting Started

### Prerequisites
Make sure you have Python 3.9+ installed on your system.

### Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/YOUR_USERNAME/BudgetTracker.git
   cd BudgetTracker
Create and activate a virtual environment:

powershell
python -m venv venv
.\venv\Scripts\Activate.ps1   # Windows
# source venv/bin/activate    # Mac/Linux
Install dependencies:

bash
pip install fastapi uvicorn pytest httpx bcrypt pyjwt
Initialize and seed the database:

bash
python -c "from backend.seed import seed; seed(force=True)"
Run the application:

bash
uvicorn backend.main:app --reload
Open your browser:
Navigate to http://127.0.0.1:8000

🔑 Test Accounts
Use these accounts to log in and test different user data:

Admin: admin / admin@123

User 1 (Arjun): User_1 / User_1_1

User 2 (Priya): User_2 / User_2_2

🧪 Running Tests
To verify the integrity of the API, security endpoints, and UI:

bash
pytest -q
Expected Output: 207 passed

🧠 Algorithms Used (DAA Core)
Feature	Algorithm	Time Complexity
Sorting Expenses	Merge Sort, Quick Sort, Heap Sort	O(N log N)
Median Expense	Randomized Quickselect	O(N) average
Overspend Streak	Max-Sum Subarray	O(N)
Duplicate Expenses	Closest Pair (Divide & Conquer)	O(N log N)
Dominant Category	Boyer-Moore Majority Vote	O(N)
Goal Funding	Fractional Knapsack (Greedy)	O(N log N)
Bill Scheduling	Job Sequencing (Greedy)	O(N log N)
Log Compression	Huffman Coding (Greedy)	O(N log N)
👨‍💻 Author
Atharva Shinde
DAA Project

