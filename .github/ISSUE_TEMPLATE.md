name: Bug report
title: "[Bug] "
description: Report a bug you found
labels: ["bug"]
body:
  - type: textarea
    id: description
    attributes:
      label: Bug description
      description: A clear and concise description of what the bug is
      placeholder: Describe the bug...

  - type: textarea
    id: steps
    attributes:
      label: Steps to reproduce
      description: Steps to reproduce the behavior
      placeholder: |
        1. Run command '...'
        2. See error...

  - type: textarea
    id: expected
    attributes:
      label: Expected behavior
      description: What you expected to happen
      placeholder: What should have happened?

  - type: textarea
    id: environment
    attributes:
      label: Environment
      description: Please fill your environment info
      value: |
        - OS: [e.g., Windows/Mac/Linux]
        - Python version: [e.g., 3.8]
        - Version: [e.g., 0.1.0]
      render: markdown

  - type: textarea
    id: additional
    attributes:
      label: Additional context
      description: Add any other context about the problem here
      placeholder: Any other relevant info...

---
name: Feature request
title: "[Feature] "
description: Suggest a new feature or enhancement
labels: ["enhancement"]
body:
  - type: textarea
    id: problem
    attributes:
      label: Problem description
      description: Is your feature request related to a problem?
      placeholder: A clear and concise description of what the problem is...

  - type: textarea
    id: solution
    attributes:
      label: Solution description
      description: A clear and concise description of what you want to happen
      placeholder: Describe the solution you'd like...

  - type: textarea
    id: alternatives
    attributes:
      label: Alternatives
      description: Describe alternatives you've considered
      placeholder: Any alternative solutions or features you've considered...

  - type: textarea
    id: context
    attributes:
      label: Additional context
      description: Add any other context or screenshots about the feature request here
      placeholder: Add any other context...

---
name: Question
title: "[Question] "
description: Ask a question about this project
labels: ["question"]
body:
  - type: textarea
    id: question
    attributes:
      label: Question
      description: Your question here
      placeholder: Ask your question...

  - type: textarea
    id: context
    attributes:
      label: Additional context
      description: Add any other context about your question
      placeholder: Any other relevant info...
