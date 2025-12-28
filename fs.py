import os

STRUCTURE = {
    "app": {
        "__init__.py": "",
        "extensions.py": "",
        "models.py": "",
        "auth": {
            "__init__.py": "",
            "routes.py": "",
            "forms.py": "",
            "utils.py": ""
        },
        "books": {
            "__init__.py": "",
            "routes.py": "",
            "services.py": "",
            "utils.py": ""
        },
        "users": {
            "__init__.py": "",
            "routes.py": "",
            "services.py": ""
        },
        "admin": {
            "__init__.py": "",
            "routes.py": ""
        },
        "templates": {
            "base.html": "",
            "auth": {},
            "books": {},
            "admin": {}
        },
        "static": {
            "css": {},
            "js": {},
            "images": {}
        }
    },
    "migrations": {},
    "tests": {
        "__init__.py": ""
    },
    "config.py": "",
    "run.py": "",
    "requirements.txt": "",
    "README.md": ""
}


def create_structure(base_path, structure):
    for name, content in structure.items():
        path = os.path.join(base_path, name)

        if isinstance(content, dict):
            os.makedirs(path, exist_ok=True)
            create_structure(path, content)
        else:
            if not os.path.exists(path):
                with open(path, "w", encoding="utf-8") as f:
                    f.write(content)


if __name__ == "__main__":
    create_structure(os.getcwd(), STRUCTURE)
    print("✅ Flask Library Management structure created in current directory.")
