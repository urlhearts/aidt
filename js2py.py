import re
import os

# Define paths
JS_FILE_PATH = r'd:\dian_project\frontend\src\utils\symbols.js'
PY_FILE_PATH = r'd:\dian_project\backend\pid_symbols.py'

def sync_symbols():
    if not os.path.exists(JS_FILE_PATH):
        print(f"Error: {JS_FILE_PATH} not found.")
        return

    with open(JS_FILE_PATH, 'r', encoding='utf-8') as f:
        js_content = f.read()

    # Extract PID_SYMBOLS object
    # Look for "export const PID_SYMBOLS = {" and the matching closing brace
    # We count braces to find the end of the object
    start_pattern = "export const PID_SYMBOLS = {"
    start_index = js_content.find(start_pattern)
    
    if start_index == -1:
        print("Error: PID_SYMBOLS not found in JS file.")
        return

    # Start from the brace
    current_index = start_index + len(start_pattern) - 1 # point to '{'
    brace_count = 0
    end_index = -1
    
    for i in range(current_index, len(js_content)):
        char = js_content[i]
        if char == '{':
            brace_count += 1
        elif char == '}':
            brace_count -= 1
            if brace_count == 0:
                end_index = i + 1
                break
    
    if end_index == -1:
        print("Error: Could not find closing brace for PID_SYMBOLS.")
        return

    js_obj_str = js_content[current_index:end_index]

    # Convert JS syntax to Python syntax
    py_obj_str = js_obj_str

    # 1. Convert keys:  name: '...'  ->  'name': '...'
    # Use a regex that matches an identifier followed by a colon, ensuring it's an object key.
    # We match start of line or space/comma/brace, then the identifier, then colon.
    # We exclude cases where the identifier is already quoted.
    
    # Pattern explanation:
    # (?<=...) lookbehind to ensure we are preceded by { , or whitespace
    # ([a-zA-Z0-9_]+) capture the key
    # (?=\s*:) lookahead to ensure followed by colon
    
    # Since lookbehind requires fixed width, we use a different approach.
    # We replace "identifier:" with "'identifier':" but we must be careful not to match inside strings.
    # However, since we are processing a raw JS object string, simplistic regex might be risky if keys appear in strings.
    # But usually keys are at the start of lines or after commas.
    
    # Let's use a robust regex for unquoted keys:
    # Matches: (start of string or non-quote char) (whitespace*) (identifier) (whitespace*) (:)
    # We capture the prefix to restore it.
    
    def quote_key(match):
        prefix = match.group(1)
        key = match.group(2)
        return f"{prefix}'{key}':"

    # Regex:
    # ([{\s,]) -> group 1: delimiter
    # ([a-zA-Z_][a-zA-Z0-9_]*) -> group 2: key (valid JS identifier)
    # \s*: -> colon
    py_obj_str = re.sub(r'([{\s,])([a-zA-Z_][a-zA-Z0-9_]*)\s*:', quote_key, py_obj_str)

    # 2. Convert backticks to triple quotes
    # `content` -> '''content'''
    py_obj_str = re.sub(r'`([^`]*)`', r"'''\1'''", py_obj_str)

    # 3. Convert booleans and null
    # Be careful not to replace inside strings. 
    # But given the structure, simple replace is mostly safe if tokens are surrounded by delimiters.
    # Let's use regex with word boundaries
    py_obj_str = re.sub(r'\btrue\b', 'True', py_obj_str)
    py_obj_str = re.sub(r'\bfalse\b', 'False', py_obj_str)
    py_obj_str = re.sub(r'\bnull\b', 'None', py_obj_str)

    # 4. Handle trailing commas? Python supports them, so no need to remove.

    # 5. Format as Python assignment
    final_content = f"# Auto-generated from symbols.js\nPID_SYMBOLS = {py_obj_str}\n"

    # Write to Python file
    with open(PY_FILE_PATH, 'w', encoding='utf-8') as f:
        f.write(final_content)
    
    print(f"Successfully synced symbols to {PY_FILE_PATH}")

if __name__ == "__main__":
    sync_symbols()
