# code_reviewer.py

import os
import fnmatch

from phi.agent import Agent

# from llm_agents import setup_agent
from utils.llm_helper import get_llm_model

def normalize_pattern(pattern):
    """Normalize exclusion patterns by removing trailing slashes."""
    return pattern.rstrip('/')

def match_recursive(item: str, pattern: str) -> bool:
    """Match a path against a glob pattern with ** support."""
    # Normalize both
    item = item.replace('\\', '/')
    pattern = pattern.replace('\\', '/')
    # Use fnmatch for simple patterns
    if '**' not in pattern:
        return fnmatch.fnmatch(item, pattern)
    # For ** patterns, check if any path suffix matches the non-** part
    parts = pattern.split('**/')
    if len(parts) == 2 and parts[0] == '':
        # Pattern like **/*.pyc or **/__pycache__
        return fnmatch.fnmatch(item, parts[1]) or fnmatch.fnmatch(os.path.basename(item), parts[1])
    return fnmatch.fnmatch(item, pattern)

def get_project_structure(path, prefix='', exclude_patterns=None):
    if exclude_patterns is None:
        exclude_patterns = []
    
    tree_structure = []
    
    # Normalize all exclude patterns
    normalized_patterns = [normalize_pattern(pattern) for pattern in exclude_patterns]
    
    # Loop through the items in the directory
    for item in sorted(os.listdir(path)):
        item_path = os.path.join(path, item)
        
        # Skip items that match the exclusion patterns
        if any(match_recursive(item, pattern) for pattern in normalized_patterns):
            continue
        
        if os.path.isdir(item_path):
            # If it's a directory, append its name and recurse into it
            tree_structure.append(f"{prefix}{item}/")
            tree_structure.extend(get_project_structure(item_path, prefix + '    ', exclude_patterns))
        # elif item.endswith('.py'):
        else:
            # If it's a .py file, append its name
            tree_structure.append(f"{prefix}{item}")
    
    return tree_structure

def project_tree(path, exclude_patterns=None):
    return '\n'.join(get_project_structure(path, exclude_patterns=exclude_patterns))

def concat_python_files(path, exclude_patterns=None, add_header=False):
    if exclude_patterns is None:
        exclude_patterns = []
    
    concatenated_code = []
    
    # Normalize all exclude patterns
    normalized_patterns = [normalize_pattern(pattern) for pattern in exclude_patterns]
    
    # Loop through the items in the directory
    for item in sorted(os.listdir(path)):
        item_path = os.path.join(path, item)
        
        # Skip items that match the exclusion patterns
        if any(match_recursive(item, pattern) for pattern in normalized_patterns):
            continue
        
        if os.path.isdir(item_path):
            # Recurse into subdirectories
            concatenated_code.append(concat_python_files(item_path, exclude_patterns))
        elif item.endswith('.py'):
            # If it's a .py file, read and add its content with a header
            with open(item_path, 'r', encoding='utf-8') as file:
                content = file.read()

            if add_header:
                concatenated_code.append(f"# {item}")
            concatenated_code.append(content)
            concatenated_code.append("")  # Add a line break between files
    
    return '\n'.join(concatenated_code)

def review(tree: str, code: str):
    prompt = f"""Review below codes. Make suggestions how to improve and evolve the code base. 
    It is important to understand what the code base aims to achieve as a whole, and further develop on that idea. 
    You should focus on functionality and features rather than readability or maintainability or error handling. 
    Premature optimization is not necessary unless the problem will come soon in a foreseeable period. 
    You should keep your response straight to the point and in a concise manner, no need prolonged explanation. 
    Ignore and skip any non-functional changes. 
    Prioritize impactful a big change over small changes. 
    Ignore adding or modifying comments. 
    Ignore changes of styling or formatting or indentation in the code. 
    Print out only the parts you made changes under each file section. Highlight potential bugs in a separate section. 
    Give your response in markdown format, and it should never exceed 256000 character length. 
    PROJECT TREE: {tree}; CODE: {code}"""
    agent = Agent(
        model=get_llm_model(model_id="o1-mini"),
    )
    response = agent.run(prompt)
    return response.content

if __name__ == "__main__":
    project_path = os.environ.get("CODE_REVIEWER_PROJECT_PATH", os.getcwd())
    
    # Define exclusion patterns (e.g., exclude folders 'test' and 'docs', and any other subfolders using **)
    exclude_patterns = [
        'kaggle_evaluation/',
        'archive/', 
        'runs/', 
        'logs/', 
        'lightning_logs/', 
        'synthetic_data/', 
        'checkpoints/', 
        'images/', 
        'evaluation/', 
        'explorers/',
        'catboost_info/', 
        '__pycache__/', 
        '.vscode/',
        'secrets/',
        'scripts/',
        'tests/',
        'output/',
        'data/',
        'downloads/',
        'config.py',
        '.env',
        '.env.dev',
        '.pytest_cache/',
        'magi.egg-info/',

        'utils/',
        'oracle.py',
        'indexer_mp.py',
        'topics.py',
        'requirements.txt',
        'pyproject.toml',
    ]
    
    # Get the project structure excluding specified folders
    tree = project_tree(project_path, exclude_patterns=exclude_patterns)
    print(tree)
    
    # Concatenate code from all .py files excluding the specified folders
    code = concat_python_files(project_path, exclude_patterns=exclude_patterns)
    print(len(code))

    with open('output/code.txt', 'w') as f:
        f.write(code)

    ans = review(tree, code)
    print(ans)

    with open('output/ans.md', 'w') as f:
        f.write(ans)
