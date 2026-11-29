"""Neutral starter templates without revealing solution algorithms."""


def make_neutral_starter(input_hint: str = "Read from standard input and print result") -> dict:
    return {
        "python": (
            "import sys\n\n"
            f"# {input_hint}\n"
            "def solve():\n"
            "    data = sys.stdin.read().splitlines()\n"
            "    # Write your solution here\n"
            "    pass\n\n"
            "if __name__ == '__main__':\n"
            "    solve()\n"
        ),
        "javascript": (
            "const fs = require('fs');\n\n"
            f"// {input_hint}\n"
            "function solve() {\n"
            "  const input = fs.readFileSync(0, 'utf8').trim();\n"
            "  // Write your solution here\n"
            "}\n\n"
            "solve();\n"
        ),
        "java": (
            "import java.io.*;\n"
            "import java.util.*;\n\n"
            f"// {input_hint}\n"
            "public class Main {\n"
            "    public static void main(String[] args) throws Exception {\n"
            "        BufferedReader br = new BufferedReader(new InputStreamReader(System.in));\n"
            "        // Write your solution here\n"
            "    }\n"
            "}\n"
        ),
        "cpp": (
            "#include <bits/stdc++.h>\n"
            "using namespace std;\n\n"
            f"// {input_hint}\n"
            "int main() {\n"
            "    ios::sync_with_stdio(false);\n"
            "    cin.tie(nullptr);\n"
            "    // Write your solution here\n"
            "    return 0;\n"
            "}\n"
        ),
    }
