"""Original demonstration MCQs. Python questions assume Python 3.12."""
from collections import Counter

# Each row is prompt | correct answer | three distractors | explanation.
CONTENT = {
    ("Python Programming", "Loops"): [
        ("What does list(range(2, 8, 2)) produce?", "[2, 4, 6]", "[2, 4, 6, 8]", "[0, 2, 4, 6]", "[2, 3, 4, 5, 6, 7]", "The stop value 8 is excluded and the step is 2."),
        ("Which statement skips the remainder of the current loop iteration?", "continue", "break", "pass", "return from loop", "continue advances to the next iteration; break exits the loop."),
        ("How many times does this body run?\nfor x in []:\n    print(x)", "0", "1", "2", "It raises an exception", "An empty iterable supplies no values."),
        ("What is n afterward?\nn = 0\nwhile n < 3:\n    n += 1", "3", "2", "4", "0", "The loop increments n until the condition n < 3 becomes false."),
        ("What is s?\ns = 0\nfor i in range(5):\n    if i == 2:\n        continue\n    s += i", "8", "10", "6", "3", "The sum is 0+1+3+4 = 8."),
        ("What is printed?\nfor i in range(3):\n    if i == 1:\n        break\nelse:\n    print('done')", "Nothing", "done", "1", "0", "A break prevents the for-else suite from running."),
        ("How many pairs are visited?\nfor i in range(3):\n    for j in range(i):\n        pass", "3", "6", "9", "0", "The inner loop visits 0+1+2 pairs."),
        ("What is list(enumerate(['p', 'q'], start=4))?", "[(4, 'p'), (5, 'q')]", "[(0, 'p'), (1, 'q')]", "[('p', 4), ('q', 5)]", "[(4, 'p'), (4, 'q')]", "enumerate pairs successive indices beginning at 4 with values."),
        ("What is a?\na = [1, 2, 3, 4]\nfor x in a[:]:\n    if x % 2 == 0:\n        a.remove(x)", "[1, 3]", "[1, 2, 3, 4]", "[2, 4]", "[1]", "Iteration uses a separate shallow copy, so both even values are removed."),
        ("What is n?\nn = 1\nfor i in range(3):\n    n = n * 2 + i", "12", "8", "10", "16", "The successive values are 2, 5 and 12."),
        ("What is printed?\nn = 0\nwhile n < 2:\n    n += 1\nelse:\n    print(n)", "2", "0", "1", "Nothing", "Normal condition exhaustion executes the while-else suite with n equal to 2."),
        ("What is out?\nout = []\nfor i in range(2):\n    for j in range(3):\n        if j == 1:\n            break\n        out.append((i, j))", "[(0, 0), (1, 0)]", "[(0, 0)]", "[(0, 0), (0, 1)]", "[]", "Each inner loop appends j=0 then breaks at j=1; the outer loop continues."),
    ],
    ("Python Programming", "Functions"): [
        ("What does a function return if execution reaches its end without return?", "None", "0", "False", "An empty string", "Python implicitly returns None."),
        ("What is f(3)?\ndef f(x):\n    return x * x", "9", "6", "3", "None", "The returned expression multiplies 3 by itself."),
        ("In def f(a, b=2), which call uses the default b?", "f(5)", "f()", "f(5, 7)", "f(b=5)", "Only a is supplied, so b takes 2."),
        ("What type does *args collect inside a Python function?", "tuple", "list", "dict", "set", "Extra positional arguments are collected in a tuple."),
        ("What is f(2, b=3)?\ndef f(a, *, b):\n    return a + b", "5", "6", "2", "TypeError", "b is keyword-only and is correctly supplied by name."),
        ("What is x after f()?\nx = 4\ndef f():\n    x = 9\nf()", "4", "9", "None", "NameError", "Assignment inside f creates a local x without changing the global x."),
        ("What is a after f(a)?\ndef f(v):\n    v.append(3)\na = [1]\nf(a)", "[1, 3]", "[1]", "[3]", "None", "The parameter refers to the same mutable list."),
        ("What is f(5)?\ndef f(n):\n    if n == 0:\n        return 0\n    return n + f(n - 1)", "15", "5", "10", "120", "The recursive sum is 5+4+3+2+1+0 = 15."),
        ("What is the second printed value?\ndef f(v=[]):\n    v.append(1)\n    return len(v)\nprint(f())\nprint(f())", "2", "1", "0", "TypeError", "The default list is created once and reused by both calls."),
        ("What is f()?\ndef make():\n    x = 2\n    def f():\n        return x\n    x = 7\n    return f\nf = make()", "7", "2", "None", "NameError", "The closure reads the enclosing variable's current binding, which is 7."),
        ("What is [f() for f in fs]?\nfs = [lambda i=i: i for i in range(3)]", "[0, 1, 2]", "[2, 2, 2]", "[3, 3, 3]", "[None, None, None]", "Each default argument captures that iteration's value."),
        ("What is next(g) after the first next(g)?\ndef values():\n    yield 4\n    return 9\ng = values()\nnext(g)", "Raises StopIteration with value 9", "Returns 9", "Returns 4", "Returns None", "A generator return ends iteration; its expression becomes StopIteration.value."),
    ],
    ("Data Structures", "Arrays"): [
        ("In a zero-indexed array of length 5, what is the last valid index?", "4", "5", "1", "6", "Indices run from 0 through length minus one."),
        ("What is the usual random-access time in a contiguous array?", "O(1)", "O(n)", "O(log n)", "O(n squared)", "The address is computed directly from the index and element size."),
        ("What is the sum of array [3, -1, 5]?", "7", "9", "6", "3", "3 minus 1 plus 5 equals 7."),
        ("Which operation usually shifts elements in a fixed contiguous array?", "Insertion at the front", "Reading index 0", "Reading the last index", "Replacing an existing element", "Front insertion moves existing elements to make space."),
        ("What is the prefix-sum array of [2, 3, -1, 4], including each current element?", "[2, 5, 4, 8]", "[0, 2, 5, 4]", "[2, 3, -1, 4]", "[8, 6, 3, 4]", "Successive cumulative totals are 2, 5, 4 and 8."),
        ("After one right rotation of [1, 2, 3, 4], what is the array?", "[4, 1, 2, 3]", "[2, 3, 4, 1]", "[4, 3, 2, 1]", "[1, 4, 2, 3]", "The last element moves to the front and others shift right."),
        ("Which pair of indices in [2, 7, 11, 15] sums to 9, using zero-based indices?", "(0, 1)", "(1, 2)", "(0, 2)", "(2, 3)", "Values at indices 0 and 1 are 2 and 7."),
        ("Using inclusive endpoints, what is the sum of indices 1 through 3 in [4, 2, 6, 1, 8]?", "9", "13", "8", "17", "The included values are 2, 6 and 1."),
        ("What is the maximum nonempty contiguous subarray sum of [-3, 4, -1, 2, -6, 3]?", "5", "8", "4", "3", "The segment [4,-1,2] totals 5; extending it reduces the total."),
        ("For [2, 1, 2, 4, 3], what are the next strictly greater values to the right, using -1 when absent?", "[4, 2, 4, -1, -1]", "[2, 2, 4, -1, -1]", "[4, 4, 4, -1, 4]", "[1, 2, 4, 3, -1]", "Equal values do not qualify; scan right for the first strictly larger value."),
        ("How many inversions (i<j and a[i]>a[j]) are in [3, 1, 2]?", "2", "1", "3", "0", "The pairs (3,1) and (3,2) are inversions."),
        ("For nonnegative array [1, 2, 1, 1, 3], what is the shortest contiguous segment length with sum at least 5?", "3", "1", "2", "4", "No single value or adjacent pair reaches 5; [1,1,3] does with length 3."),
    ],
    ("Data Structures", "Stacks"): [
        ("Which removal order characterizes a stack?", "Last in, first out", "First in, first out", "Smallest first", "Random order", "The most recently pushed item is popped first."),
        ("Push 2, push 5, then pop. Which value is returned?", "5", "2", "7", "No value", "5 is at the top."),
        ("What does peek normally do?", "Reads the top without removing it", "Removes the bottom", "Sorts the stack", "Clears the stack", "Peek is a non-removing top access."),
        ("Popping an empty stack is commonly called what?", "Underflow", "Overflow", "Rotation", "Collision", "Underflow means removal was requested without an available item."),
        ("What remains bottom-to-top after push A, push B, pop, push C?", "A, C", "B, C", "A, B, C", "C, A", "B is removed before C is pushed."),
        ("Which bracket string is balanced?", "([]{})", "([)]", "(()", "][", "Each closing bracket matches the latest unmatched opener."),
        ("What is the value of postfix expression 8 3 - 2 *?", "10", "2", "-10", "22", "Compute 8-3=5, then 5*2=10."),
        ("A stack uses an array and top=-1 for empty. After three pushes and one pop, what is top?", "1", "2", "3", "0", "The index changes -1 to 0 to 1 to 2 and then back to 1."),
        ("For input pushed in order 1,2,3, which pop sequence is impossible with one stack?", "3,1,2", "1,2,3", "2,1,3", "3,2,1", "After popping 3 first, 2 lies above 1 and must be popped before 1."),
        ("What is the value of postfix expression 5 1 2 + 4 * + 3 -?", "14", "20", "17", "8", "1+2=3, times 4 is 12, plus 5 is 17, minus 3 is 14."),
        ("In a monotonic-stack scan, each item is pushed once and popped at most once. Total stack operations for n items are what?", "O(n)", "O(n squared)", "O(log n)", "O(2 to the n)", "At most n pushes and n pops give a linear total."),
        ("A min-stack pushes 5,3,3,4 then pops twice. What is the minimum afterward?", "3", "5", "4", "Empty", "The remaining stack is [5,3], so duplicate minima must be tracked correctly."),
    ],
    ("Quantitative Aptitude", "Percentages"): [
        ("What is 15% of 240?", "36", "24", "48", "30", "240*15/100 = 36."),
        ("18 is what percentage of 60?", "30%", "18%", "36%", "40%", "18/60*100 = 30%."),
        ("A price of 80 rises by 25%. What is the new price?", "100", "105", "95", "120", "80*1.25 = 100."),
        ("What is the price after a 10% discount on 350?", "315", "340", "300", "325", "350*0.9 = 315."),
        ("A value rises by 20% then falls by 20%. What is the net change?", "4% decrease", "No change", "4% increase", "20% decrease", "1.2*0.8 = 0.96 of the original."),
        ("After a 25% reduction a value is 90. What was it originally?", "120", "112.5", "115", "135", "The original is 90/0.75 = 120."),
        ("A population of 1000 grows by 10% each year for two years. What is it then?", "1210", "1200", "1100", "1220", "1000*1.1*1.1 = 1210."),
        ("A score changes from 40 to 50. What is the percentage increase relative to 40?", "25%", "10%", "20%", "50%", "The increase 10 divided by the base 40 is 25%."),
        ("A price includes 20% tax and totals 144. What is the pre-tax price?", "120", "115.2", "124", "172.8", "The pre-tax amount is 144/1.2 = 120."),
        ("An item is marked 50% above cost then discounted 20%. What is profit as a percentage of cost?", "20%", "30%", "10%", "25%", "Selling price is 1.5*0.8=1.2 times cost."),
        ("Water is 30% of a 200-litre mixture. How much pure water must be added to make water 50%?", "80 litres", "40 litres", "60 litres", "100 litres", "Solve (60+x)/(200+x)=0.5, giving x=80."),
        ("A quantity falls by 40%. By what percentage must the reduced quantity increase to restore the original? Round to two decimal places.", "66.67%", "40.00%", "60.00%", "50.00%", "The needed increase is 0.4/0.6*100 = 66.666...%, rounded to 66.67%."),
    ],
    ("Quantitative Aptitude", "Ratios"): [
        ("Simplify the ratio 18:24.", "3:4", "2:3", "4:3", "6:8", "Divide both terms by their greatest common divisor, 6."),
        ("Divide 60 in the ratio 2:3. What is the smaller share?", "24", "20", "30", "36", "There are five parts, so the smaller share is 60*2/5=24."),
        ("If red:blue beads = 3:5 and there are 15 red beads, how many are blue?", "25", "9", "20", "30", "One part is 5 beads; five parts are 25."),
        ("What fraction of a total belongs to A when A:B = 4:7?", "4/11", "4/7", "7/11", "3/11", "A accounts for 4 of the 11 combined parts."),
        ("If A:B=2:3 and B:C=4:5, what is A:C?", "8:15", "2:5", "3:5", "8:12", "Make B=12: A=8 and C=15."),
        ("Two ages are in ratio 3:5 and sum to 64. What is their difference?", "16", "8", "24", "32", "Each of eight parts is 8; the difference is two parts."),
        ("A recipe has flour:sugar=5:2. For 350 g flour, how much sugar is needed?", "140 g", "100 g", "175 g", "700 g", "350/5*2 = 140 g."),
        ("Two workers' times for the same job are in ratio 2:3. What is their work-rate ratio in the same order?", "3:2", "2:3", "4:9", "1:1", "Rate is inversely proportional to completion time for a fixed job."),
        ("A:B=2:3. Adding 10 to each makes the ratio 3:4. What was A?", "20", "10", "30", "40", "Let A=2k and B=3k; 4(2k+10)=3(3k+10) gives k=10."),
        ("Milk:water=7:3 in 40 litres. How much water must be added to obtain 7:5?", "8 litres", "4 litres", "12 litres", "20 litres", "Milk remains 28 litres; target water is 28*5/7=20, up from 12."),
        ("A invests 3000 for 12 months and B invests 4000 for 6 months. In what ratio should profit be shared by capital-times-time?", "3:2", "3:4", "1:2", "2:3", "Capital-months are 36000 and 24000, simplifying to 3:2."),
        ("A:B=3:4 and B:C=6:7. If A+B+C=105, what is C?", "42", "28", "36", "48", "The combined ratio is 9:12:14; 105/35=3 per part, so C=14*3=42.")
    ],
}


def questions():
    rows = []
    for (subject, topic), items in CONTENT.items():
        for index, (prompt, correct, *rest) in enumerate(items):
            distractors, explanation = rest[:3], rest[3]
            options = distractors[:]
            options.insert(index % 4, correct)
            rows.append(dict(dataset_id=f"demo-v1-{topic.lower()}-{index+1:02}", subject=subject,
                             topic=topic, prompt=prompt, options=options, correct_answer=correct,
                             explanation=explanation, difficulty=("easy", "medium", "hard")[index//4],
                             estimated_solving_time_seconds=(60, 90, 150)[index//4]))
    validate(rows)
    return rows


def validate(rows):
    assert len(rows) == 72
    assert len({r['dataset_id'] for r in rows}) == len(rows)
    assert len({r['prompt'].strip().casefold() for r in rows}) == len(rows)
    counts = Counter()
    for row in rows:
        assert (row['subject'], row['topic']) in CONTENT
        assert row['difficulty'] in ('easy', 'medium', 'hard')
        assert row['prompt'].strip() and row['explanation'].strip()
        assert len(row['options']) == len(set(row['options'])) == 4
        assert all(option.strip() for option in row['options'])
        assert row['options'].count(row['correct_answer']) == 1
        counts[row['subject'], row['topic'], row['difficulty']] += 1
    assert len(counts) == 18 and set(counts.values()) == {4}
