from django.core.management.base import BaseCommand
from tests_module.models import TestCategory, Question
from interviews.models import InterviewQuestionBank
from coding.curriculum.starter import make_neutral_starter
from coding.models import CodingProblem, CodingTestCase
from services.rag import seed_companies_and_roles


# Each tuple: (question_text, option_a, option_b, option_c, option_d, correct_option, difficulty)

APTITUDE = [
    ("If a train travels 60 km in 1.5 hours, what is its speed?", "30 km/h", "40 km/h", "45 km/h", "50 km/h", "b", "easy"),
    ("What is 15% of 200?", "20", "25", "30", "35", "c", "easy"),
    ("Find the next number: 2, 4, 8, 16, ?", "20", "24", "32", "36", "c", "easy"),
    ("If A=1, B=2... what is the value of 'CAT'?", "24", "26", "28", "30", "a", "medium"),
    ("A shop sells an item at 20% profit. If cost price is 500, selling price is?", "550", "580", "600", "620", "c", "easy"),
    ("A can do a piece of work in 10 days, B in 15 days. Working together, how many days?", "5", "6", "8", "9", "b", "medium"),
    ("The average of 5 numbers is 20. If one number is removed, the average becomes 18. The removed number is?", "24", "26", "28", "30", "c", "medium"),
    ("A sum of money doubles itself in 8 years at simple interest. Find the rate of interest.", "10%", "12.5%", "15%", "20%", "b", "medium"),
    ("If the ratio of two numbers is 3:4 and their sum is 63, find the larger number.", "27", "30", "36", "40", "c", "medium"),
    ("A car covers 150 km in 3 hours. What distance will it cover in 5 hours at the same speed?", "200 km", "220 km", "250 km", "270 km", "c", "easy"),
    ("What is the missing number: 3, 6, 11, 18, 27, ?", "36", "38", "40", "42", "b", "hard"),
    ("Two pipes can fill a tank in 12 and 15 minutes. Together, how long will they take?", "6.67 min", "7 min", "8 min", "9 min", "a", "hard"),
    ("If 5 workers can build a wall in 20 days, how many days will 10 workers take?", "5", "8", "10", "12", "c", "medium"),
    ("A person walks 8 km north, then 6 km east. How far is he from the starting point?", "8 km", "10 km", "12 km", "14 km", "b", "medium"),
    ("What is the compound interest on 1000 at 10% per annum for 2 years?", "100", "200", "210", "220", "c", "hard"),
    ("The sum of ages of a father and son is 60. Six years ago, father's age was 5 times the son's. Find son's current age.", "12", "14", "16", "18", "b", "hard"),
    ("If the cost price of 20 articles equals the selling price of 16 articles, find the profit %.", "20%", "25%", "30%", "35%", "b", "hard"),
    ("A train 120 m long crosses a pole in 10 seconds. What is its speed in km/h?", "36 km/h", "40 km/h", "43.2 km/h", "45 km/h", "c", "hard"),
    ("What comes next in the series: J, F, M, A, M, ?", "J", "S", "A", "N", "a", "easy"),
    ("A number when divided by 5 leaves remainder 3. What is the remainder when its square is divided by 5?", "1", "2", "3", "4", "d", "hard"),
]

TECHNICAL = [
    ("Which data structure uses FIFO order?", "Stack", "Queue", "Tree", "Graph", "b", "easy"),
    ("What does HTTP stand for?", "HyperText Transfer Protocol", "High Transfer Text Protocol", "Hyperlink Text Protocol", "None", "a", "easy"),
    ("Which of these is a NoSQL database?", "MySQL", "PostgreSQL", "MongoDB", "SQLite", "c", "easy"),
    ("What is the time complexity of binary search?", "O(n)", "O(log n)", "O(n^2)", "O(1)", "b", "medium"),
    ("Which language is primarily used for styling web pages?", "HTML", "CSS", "JS", "Python", "b", "easy"),
    ("What does REST stand for in REST APIs?", "Representational State Transfer", "Remote State Transfer", "Relational State Transfer", "None", "a", "medium"),
    ("Which HTTP method is idempotent?", "POST", "GET", "PATCH", "CONNECT", "b", "medium"),
    ("In OOP, what is encapsulation?", "Hiding internal state and requiring interaction via methods", "Multiple inheritance", "Compile-time polymorphism", "Memory management", "a", "medium"),
    ("What is the primary key in a relational database?", "A column that can have duplicate values", "A column uniquely identifying each row", "A foreign key reference", "An index only", "b", "easy"),
    ("Which sorting algorithm has the best average time complexity?", "Bubble sort", "Merge sort", "Selection sort", "Insertion sort", "b", "medium"),
    ("What is a race condition?", "A CPU scheduling algorithm", "Two or more threads accessing shared data unsafely", "A network latency issue", "A memory leak", "b", "hard"),
    ("Which of the following is NOT a Python data type?", "list", "tuple", "dict", "array", "d", "easy"),
    ("What does JWT stand for?", "JSON Web Token", "Java Web Token", "JavaScript Web Token", "None", "a", "medium"),
    ("What is the purpose of an index in a database?", "To enforce foreign keys", "To speed up data retrieval", "To store backups", "To validate schema", "b", "medium"),
    ("Which layer of the OSI model handles routing?", "Data Link", "Network", "Transport", "Session", "b", "hard"),
    ("What is Django ORM used for?", "Styling templates", "Interacting with the database using Python objects", "Handling HTTP routing only", "Frontend rendering", "b", "medium"),
    ("What does CORS stand for?", "Cross-Origin Resource Sharing", "Cross-Object Resource Security", "Cross-Origin Request Security", "None", "a", "medium"),
    ("Which is true about a stack data structure?", "FIFO", "LIFO", "Random access", "Sorted order", "b", "easy"),
    ("What is the main benefit of using a CDN?", "Faster delivery of static content via geographically distributed servers", "Database replication", "Server-side rendering", "Authentication", "a", "medium"),
    ("Which command creates a new Git branch?", "git branch <name>", "git commit -b <name>", "git new <name>", "git checkout --create", "a", "easy"),
]

HR = [
    ("What motivates you to perform well at work?", "Money", "Growth & learning", "Fear", "Nothing", "b", "easy"),
    ("How do you handle workplace conflict?", "Avoid it", "Discuss & resolve calmly", "Escalate immediately", "Ignore it", "b", "easy"),
    ("What is most important in a team?", "Hierarchy", "Communication", "Competition", "Isolation", "b", "easy"),
    ("How do you prioritize tasks?", "Randomly", "By urgency & importance", "By personal preference", "Last-minute", "b", "medium"),
    ("Why should we hire you?", "No reason", "Relevant skills & passion", "Need a job", "Friend works here", "b", "easy"),
    ("How do you handle constructive criticism?", "Get defensive", "Listen and improve", "Ignore it", "Argue back", "b", "easy"),
    ("What would you do if you disagreed with your manager's decision?", "Comply silently and resent it", "Share your perspective respectfully, then align", "Refuse to do the task", "Complain to colleagues", "b", "medium"),
    ("How do you stay productive under pressure?", "Panic", "Break tasks down and stay focused", "Multitask everything at once", "Wait for deadline pressure to pass", "b", "medium"),
    ("What does teamwork mean to you?", "Doing everything yourself", "Working towards a shared goal with mutual support", "Following orders only", "Competing with teammates", "b", "easy"),
    ("How would you describe your ideal work environment?", "Isolated and unstructured", "Collaborative, with clear goals and feedback", "Fully remote with no communication", "Highly competitive with no support", "b", "medium"),
    ("What's the best way to handle a missed deadline?", "Hide it", "Communicate early and propose a plan", "Blame teammates", "Ignore it until asked", "b", "medium"),
    ("How do you approach learning a new skill for a job?", "Avoid it until forced", "Break it into steps and practice consistently", "Expect to know it instantly", "Ask someone else to do it", "b", "easy"),
]

# 8-value tuples: text, a, b, c, d, correct, difficulty, is_coding
CODING = [
    ("Which keyword is used to define a function in Python?", "func", "def", "function", "lambda", "b", "easy", True),
    ("What does API stand for?", "Application Programming Interface", "Applied Program Interaction", "App Process Integration", "None", "a", "easy", False),
    ("Which is a valid way to create an array in JS?", "let a = []", "let a = {}", "let a = ()", "let a = <>", "a", "easy", True),
    ("What does SQL 'JOIN' do?", "Deletes rows", "Combines rows from tables", "Creates a table", "Sorts data", "b", "medium", False),
    ("Which sorting algorithm has best average time complexity O(n log n)?", "Bubble sort", "Merge sort", "Selection sort", "Insertion sort", "b", "medium", True),
    ("What is the output of print(2 ** 3) in Python?", "6", "8", "9", "Error", "b", "easy", True),
    ("Which data structure is best for implementing recursion internally?", "Queue", "Stack", "Heap", "Graph", "b", "medium", True),
    ("What is the time complexity of accessing an element in a hash map on average?", "O(n)", "O(log n)", "O(1)", "O(n^2)", "c", "medium", True),
    ("In Python, what does len([1,2,3]) return?", "2", "3", "4", "Error", "b", "easy", True),
    ("Which of these correctly reverses a string in Python?", "s[::-1]", "s.reverse()", "reverse(s)", "s[:-1]", "a", "medium", True),
    ("What will [1,2,3] + [4,5] return in Python?", "[1,2,3,4,5]", "Error", "[5,7,3]", "[1,2,3,[4,5]]", "a", "easy", True),
    ("What is a linked list node typically composed of?", "Only data", "Data and a pointer to the next node", "Only a pointer", "Index and hash", "b", "easy", True),
    ("Which algorithmic technique does merge sort use?", "Greedy", "Divide and conquer", "Dynamic programming", "Backtracking", "b", "medium", True),
    ("What is the space complexity of an in-place quicksort (excluding recursion stack)?", "O(1)", "O(n)", "O(log n)", "O(n^2)", "a", "hard", True),
    ("Which approach best finds duplicate elements in an array efficiently?", "Nested loops O(n^2)", "Using a hash set O(n)", "Sorting then scanning O(n log n)", "Both b and c are efficient options", "d", "medium", True),
]


APTITUDE_SECTION_EXTRAS = [
    # Logical Reasoning
    ("Find the odd one out: 3, 5, 11, 14, 17, 21", "11", "14", "17", "21", "b", "easy", "logical", "Number Patterns", "14 is the only even number in the sequence."),
    ("If all roses are flowers and some flowers fade quickly, which statement must be true?", "All roses fade quickly", "Some roses may fade quickly", "No flowers are roses", "All flowers are roses", "b", "medium", "logical", "Syllogisms", "From 'all roses are flowers' and 'some flowers fade quickly', some roses may be among those flowers."),
    ("Pointing to a photo, Rahul said 'He is the son of my father's only son.' Who is in the photo?", "Rahul's brother", "Rahul's cousin", "Rahul's son", "Rahul's uncle", "c", "medium", "logical", "Blood Relations", "Rahul's father's only son is Rahul himself, so the person is Rahul's son."),
    ("In a certain code, TABLE is written as UBCMF. How is CHAIR written?", "DIBJS", "DIBJT", "DJBJS", "CHBJS", "a", "easy", "logical", "Coding-Decoding", "Each letter shifts forward by +1 in the alphabet."),
    # Verbal / English
    ("Choose the word closest in meaning to 'PRAGMATIC':", "Idealistic", "Practical", "Reckless", "Ambiguous", "b", "medium", "verbal", "Vocabulary & Synonyms", "Pragmatic means dealing with things sensibly and realistically (practical)."),
    ("Identify the grammatically correct sentence:", "Neither of the students have arrived.", "Neither of the students has arrived.", "Neither of the student has arrived.", "Neither of students has arrived.", "b", "medium", "verbal", "Subject-Verb Agreement", "'Neither' takes a singular verb ('has arrived') with a plural noun after 'of'."),
    ("Choose the antonym of 'MITIGATE':", "Alleviate", "Aggravate", "Soften", "Lessen", "b", "medium", "verbal", "Antonyms", "Mitigate means to make less severe; aggravate means to make worse."),
    ("Fill in the blank: The engineer ___ the deployment before the traffic spike.", "completing", "completed", "had complete", "will completing", "b", "easy", "verbal", "Tenses", "Simple past tense 'completed' fits the completed past action."),
    # Data Interpretation
    ("Sales grew from 200 units in Q1 to 250 units in Q2. What is the percentage increase?", "20%", "25%", "30%", "50%", "b", "easy", "data_interpretation", "Percentage Change", "Increase = 50/200 * 100 = 25%."),
    ("A company's expenses are 40% Salaries, 25% Cloud, 20% Marketing, 15% Ops. If total expense is $200,000, what is Cloud cost?", "$40,000", "$50,000", "$60,000", "$30,000", "b", "easy", "data_interpretation", "Pie Charts", "25% of $200,000 = $50,000."),
    ("Monthly revenue (in $K): Jan=40, Feb=50, Mar=60, Apr=50. What is the average monthly revenue?", "$45K", "$50K", "$52K", "$55K", "b", "easy", "data_interpretation", "Averages & Tables", "(40 + 50 + 60 + 50) / 4 = 200 / 4 = 50 ($50K)."),
    ("If Team A resolves 120 tickets in 4 hours and Team B resolves 150 tickets in 6 hours, what is the ratio of their rates?", "6:5", "5:4", "4:5", "3:2", "a", "medium", "data_interpretation", "Ratios & Rates", "Team A = 30/hr, Team B = 25/hr. Ratio = 30:25 = 6:5."),
]

CODING_PROBLEMS = [
    {
        "title": "Two Sum",
        "slug": "two-sum",
        "difficulty": "easy",
        "topic": "Arrays & Hashing",
        "statement": "Given an integer N, a target T, and N space-separated integers on the next line, print the 0-based indices (i j, i < j) of the two numbers that add up to T.",
        "constraints": "2 <= N <= 10^4",
        "input_format": "Line 1: N T\nLine 2: N space-separated integers",
        "output_format": "Two space-separated indices i j",
        "sample_input": "4 9\n2 7 11 15",
        "sample_output": "0 1",
        "starter_code": make_neutral_starter("Line 1: N T, Line 2: array elements"),
        "test_cases": [
            ("4 9\n2 7 11 15", "0 1", True, 25),
            ("3 6\n3 2 4", "1 2", True, 25),
            ("2 6\n3 3", "0 1", False, 25),
            ("5 10\n1 4 5 6 9", "1 3", False, 25),
        ],
    },
    {
        "title": "Valid Palindrome String",
        "slug": "valid-palindrome",
        "difficulty": "easy",
        "topic": "Strings & Two Pointers",
        "statement": "Given a string S, print YES if S reads the same forward and backward (ignoring non-alphanumeric characters and case), otherwise print NO.",
        "constraints": "1 <= |S| <= 10^5",
        "input_format": "A single line string S",
        "output_format": "YES or NO",
        "sample_input": "A man, a plan, a canal: Panama",
        "sample_output": "YES",
        "starter_code": make_neutral_starter("Read string S and print YES or NO"),
        "test_cases": [
            ("A man, a plan, a canal: Panama", "YES", True, 25),
            ("race a car", "NO", True, 25),
            ("Was it a car or a cat I saw?", "YES", False, 25),
            ("OpenAI2026", "NO", False, 25),
        ],
    },
    {
        "title": "Maximum Subarray Sum",
        "slug": "max-subarray",
        "difficulty": "medium",
        "topic": "Dynamic Programming / Kadane",
        "statement": "Given N and N space-separated integers, find the maximum possible sum of a contiguous non-empty subarray.",
        "constraints": "1 <= N <= 10^5",
        "input_format": "Line 1: N\nLine 2: N integers",
        "output_format": "Maximum subarray sum",
        "sample_input": "9\n-2 1 -3 4 -1 2 1 -5 4",
        "sample_output": "6",
        "starter_code": make_neutral_starter("Line 1: N, Line 2: array elements"),
        "test_cases": [
            ("9\n-2 1 -3 4 -1 2 1 -5 4", "6", True, 25),
            ("1\n5", "5", True, 25),
            ("4\n-5 -2 -8 -1", "-1", False, 25),
            ("5\n5 4 -1 7 8", "23", False, 25),
        ],
    },
]


class Command(BaseCommand):
    help = 'Seed a real question bank for test categories, aptitude sections, coding problems, companies/roles, and RAG KB.'

    def handle(self, *args, **options):
        self.stdout.write('Seeding question bank (this replaces any existing questions)...')

        apt_cat, _ = TestCategory.objects.get_or_create(name='aptitude')
        Question.objects.filter(category=apt_cat).delete()
        for idx, (text, a, b, c, d, correct, difficulty) in enumerate(APTITUDE):
            section = 'logical' if idx in (2, 10, 18) else 'quantitative'
            Question.objects.create(
                category=apt_cat, section=section, topic=section.title(),
                text=text, option_a=a, option_b=b, option_c=c, option_d=d,
                correct_option=correct, difficulty=difficulty,
            )
        for text, a, b, c, d, correct, difficulty, section, topic, expl in APTITUDE_SECTION_EXTRAS:
            Question.objects.create(
                category=apt_cat, section=section, topic=topic, explanation=expl,
                text=text, option_a=a, option_b=b, option_c=c, option_d=d,
                correct_option=correct, difficulty=difficulty,
            )

        for cat_name, questions in [('technical', TECHNICAL), ('hr', HR)]:
            cat, _ = TestCategory.objects.get_or_create(name=cat_name)
            Question.objects.filter(category=cat).delete()
            for text, a, b, c, d, correct, difficulty in questions:
                Question.objects.create(
                    category=cat, section='general', topic=cat_name.title(),
                    text=text, option_a=a, option_b=b, option_c=c, option_d=d,
                    correct_option=correct, difficulty=difficulty,
                )

        cat, _ = TestCategory.objects.get_or_create(name='coding')
        Question.objects.filter(category=cat).delete()
        for text, a, b, c, d, correct, difficulty, is_coding in CODING:
            Question.objects.create(
                category=cat, section='general', topic='Coding Concepts',
                text=text, option_a=a, option_b=b, option_c=c, option_d=d,
                correct_option=correct, difficulty=difficulty, is_coding=is_coding,
            )

        total_questions = len(APTITUDE) + len(APTITUDE_SECTION_EXTRAS) + len(TECHNICAL) + len(HR) + len(CODING)
        self.stdout.write(self.style.SUCCESS(f'Seeded {total_questions} test questions across 4 categories.'))

        for pdata in CODING_PROBLEMS:
            prob, _ = CodingProblem.objects.update_or_create(
                slug=pdata["slug"],
                defaults={
                    "title": pdata["title"],
                    "difficulty": pdata["difficulty"],
                    "topic": pdata["topic"],
                    "statement": pdata["statement"],
                    "constraints": pdata["constraints"],
                    "input_format": pdata["input_format"],
                    "output_format": pdata["output_format"],
                    "sample_input": pdata["sample_input"],
                    "sample_output": pdata["sample_output"],
                    "starter_code": pdata["starter_code"],
                    "is_active": True,
                },
            )
            prob.test_cases.all().delete()
            for order_idx, (inp, out, is_sample, pts) in enumerate(pdata["test_cases"]):
                CodingTestCase.objects.create(
                    problem=prob, input_data=inp, expected_output=out,
                    is_sample=is_sample, points=pts, order=order_idx,
                )
        self.stdout.write(self.style.SUCCESS(f'Seeded {len(CODING_PROBLEMS)} coding problems with sample & hidden test cases.'))

        interview_questions = {
            'technical': [
                "Explain the difference between SQL and NoSQL databases.",
                "What is the time complexity of binary search?",
                "Describe REST API principles.",
                "What is the difference between synchronous and asynchronous programming?",
                "How does garbage collection work in most programming languages?",
                "What is the difference between a process and a thread?",
                "Explain the concept of normalization in databases.",
                "What is the difference between authentication and authorization?",
                "How would you design a URL shortening service?",
                "What is the difference between SQL JOINs (INNER, LEFT, RIGHT, FULL)?",
            ],
            'hr': [
                "Tell me about yourself.",
                "Why do you want to work with us?",
                "Describe a time you handled conflict at work.",
                "What are your greatest strengths and weaknesses?",
                "Where do you see yourself in 5 years?",
                "Why should we hire you over other candidates?",
                "Describe a situation where you had to work with a difficult teammate.",
                "How do you handle criticism from a manager?",
            ],
            'behavioral': [
                "Describe a challenging project and how you overcame obstacles.",
                "Tell me about a time you failed and what you learned.",
                "How do you handle tight deadlines?",
                "Describe a time you worked in a team to achieve a goal.",
                "Tell me about a time you took initiative without being asked.",
                "Describe a time you had to learn something new quickly.",
            ],
            'coding': [
                "Explain how you would reverse a linked list.",
                "How would you find duplicate elements in an array efficiently?",
                "Explain the concept of recursion with an example.",
                "How do you optimize a slow database query?",
                "Explain the difference between a stack and a queue with a real-world example.",
                "How would you detect a cycle in a linked list?",
                "Explain how a hash map works internally.",
                "How would you approach solving the 'two sum' problem?",
            ],
        }
        for itype, qs in interview_questions.items():
            InterviewQuestionBank.objects.filter(interview_type=itype).delete()
            for q in qs:
                InterviewQuestionBank.objects.create(interview_type=itype, text=q)

        total_interview_qs = sum(len(v) for v in interview_questions.values())
        self.stdout.write(self.style.SUCCESS(f'Seeded {total_interview_qs} interview questions across 4 types.'))

        rag_stats = seed_companies_and_roles()
        self.stdout.write(self.style.SUCCESS(f'Seeded companies/roles/RAG KB: {rag_stats}'))
        self.stdout.write(self.style.SUCCESS('Done. Safe to re-run.'))
