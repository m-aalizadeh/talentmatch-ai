SKILL_DICTIONARY = {
    # Programming languages
    "JavaScript": {
        "aliases": ["JS", "ECMAScript", "ES6+"],
        "category": "programming_language",
    },
    "TypeScript": {
        "aliases": ["TS"],
        "category": "programming_language",
    },
    "Python": {
        "aliases": [],
        "category": "programming_language",
    },
    "Java": {
        "aliases": [],
        "category": "programming_language",
    },
    "C#": {
        "aliases": ["C Sharp", "C-Sharp"],
        "category": "programming_language",
    },
    "C++": {
        "aliases": ["CPP"],
        "category": "programming_language",
    },
    "PHP": {
        "aliases": [],
        "category": "programming_language",
    },
    "Go": {
        "aliases": ["Golang"],
        "category": "programming_language",
    },
    # Frontend technologies
    "React": {
        "aliases": ["React.js", "ReactJS"],
        "category": "frontend",
    },
    "Next.js": {
        "aliases": ["NextJS"],
        "category": "frontend",
    },
    "Redux": {
        "aliases": [],
        "category": "frontend",
    },
    "Context API": {
        "aliases": ["React Context API"],
        "category": "frontend",
    },
    "Angular": {
        "aliases": ["AngularJS"],
        "category": "frontend",
    },
    "Vue.js": {
        "aliases": ["Vue", "VueJS"],
        "category": "frontend",
    },
    "HTML": {
        "aliases": ["HTML5"],
        "category": "frontend",
    },
    "CSS": {
        "aliases": ["CSS3"],
        "category": "frontend",
    },
    "Tailwind CSS": {
        "aliases": ["Tailwind"],
        "category": "frontend",
    },
    "Material UI": {
        "aliases": ["Material-UI", "MUI"],
        "category": "frontend",
    },
    "i18next": {
        "aliases": [],
        "category": "frontend",
    },
    # Backend technologies and API design
    "Node.js": {
        "aliases": ["NodeJS", "Node JS"],
        "category": "backend",
    },
    "NestJS": {
        "aliases": ["Nest.js"],
        "category": "backend",
    },
    "Express.js": {
        "aliases": ["Express", "ExpressJS"],
        "category": "backend",
    },
    "FastAPI": {
        "aliases": [],
        "category": "backend",
    },
    "Django": {
        "aliases": [],
        "category": "backend",
    },
    "Socket.IO": {
        "aliases": ["Socket.io", "SocketIO", "Socket IO"],
        "category": "backend",
    },
    "REST API Design": {
        "aliases": [
            "REST API",
            "REST APIs",
            "RESTful API",
            "RESTful APIs",
            "RESTful API design",
        ],
        "category": "backend",
    },
    "API Gateway": {
        "aliases": [],
        "category": "backend",
    },
    "API Integration": {
        "aliases": ["API integrations"],
        "category": "backend",
    },
    "Data Contract Design": {
        "aliases": [
            "API and data-contract design",
            "data-contract design",
            "data contract design",
        ],
        "category": "backend",
    },
    # Databases and data access
    "PostgreSQL": {
        "aliases": ["Postgres"],
        "category": "database",
    },
    "MySQL": {
        "aliases": [],
        "category": "database",
    },
    "MongoDB": {
        "aliases": [],
        "category": "database",
    },
    "Mongoose": {
        "aliases": [],
        "category": "database",
    },
    "Redis": {
        "aliases": [],
        "category": "database",
    },
    "SQL": {
        "aliases": [],
        "category": "database",
    },
    # Security
    "JWT": {
        "aliases": [
            "JSON Web Token",
            "JSON Web Tokens",
            "JWT authentication",
            "JWT-based authentication",
        ],
        "category": "security",
    },
    "RBAC": {
        "aliases": [
            "Role-Based Access Control",
            "Role Based Access Control",
        ],
        "category": "security",
    },
    # Tools and development tooling
    "Git": {
        "aliases": [],
        "category": "tools",
    },
    "Postman": {
        "aliases": [],
        "category": "tools",
    },
    "SonarLint": {
        "aliases": [],
        "category": "tools",
    },
    "Webpack": {
        "aliases": [],
        "category": "tools",
    },
    "Chrome DevTools": {
        "aliases": ["Chrome Developer Tools"],
        "category": "tools",
    },
    # Cloud and DevOps
    "Docker": {
        "aliases": [],
        "category": "devops",
    },
    "Kubernetes": {
        "aliases": ["K8s"],
        "category": "devops",
    },
    "AWS": {
        "aliases": ["Amazon Web Services"],
        "category": "cloud",
    },
    # AI / ML / data science
    "Machine Learning": {
        "aliases": ["ML"],
        "category": "ai_ml",
    },
    "Deep Learning": {
        "aliases": ["DL"],
        "category": "ai_ml",
    },
    "NLP": {
        "aliases": ["Natural Language Processing"],
        "category": "ai_ml",
    },
    "LLM": {
        "aliases": ["Large Language Model", "Large Language Models"],
        "category": "ai_ml",
    },
    "RAG": {
        "aliases": ["Retrieval Augmented Generation", "Retrieval-Augmented Generation"],
        "category": "ai_ml",
    },
    "scikit-learn": {
        "aliases": ["sklearn", "scikit learn"],
        "category": "ai_ml",
    },
    "TensorFlow": {
        "aliases": [],
        "category": "ai_ml",
    },
    "PyTorch": {
        "aliases": [],
        "category": "ai_ml",
    },
    "pandas": {
        "aliases": [],
        "category": "data_science",
    },
    "NumPy": {
        "aliases": [],
        "category": "data_science",
    },
    "TF-IDF": {
        "aliases": ["TFIDF"],
        "category": "ai_ml",
    },
    "Word Embeddings": {
        "aliases": [],
        "category": "ai_ml",
    },
    "Text Classification": {
        "aliases": [],
        "category": "ai_ml",
    },
    "spaCy": {
        "aliases": [],
        "category": "ai_ml",
    },
    "Sentence Transformers": {
        "aliases": [],
        "category": "ai_ml",
    },
    "GLiNER": {
        "aliases": [],
        "category": "ai_ml",
    },
    # Standards and domain-specific APIs
    "TM Forum Open APIs": {
        "aliases": [
            "TM Forum Open API",
            "TM Forum Open API specifications",
            "TM Forum Open APIs specifications",
        ],
        "category": "api_standards",
    },
    # Engineering practices and delivery methodologies. These are kept in
    # separate categories rather than mixed with named technologies.
    "State Management": {
        "aliases": [],
        "category": "engineering_practice",
    },
    "Responsive Design": {
        "aliases": [],
        "category": "engineering_practice",
    },
    "Component-Based Architecture": {
        "aliases": [],
        "category": "engineering_practice",
    },
    "Software Architecture": {
        "aliases": [],
        "category": "engineering_practice",
    },
    "Code Splitting": {
        "aliases": [],
        "category": "engineering_practice",
    },
    "Lazy Loading": {
        "aliases": [],
        "category": "engineering_practice",
    },
    "Performance Optimization": {
        "aliases": [],
        "category": "engineering_practice",
    },
    "Code Review": {
        "aliases": ["Code Reviews"],
        "category": "engineering_practice",
    },
    "Debugging": {
        "aliases": [],
        "category": "engineering_practice",
    },
    "AI-assisted Coding": {
        "aliases": ["AI assisted coding"],
        "category": "engineering_practice",
    },
    "Agile": {
        "aliases": [],
        "category": "methodology",
    },
    "Scrum": {
        "aliases": [],
        "category": "methodology",
    },
}
