category: fixed
When the playbook script runs in an engine-started QE acceptance review, it reads Garden’s `package.json` before recording a verdict. If it cannot read the file, the script stops before storing a verdict. Core can still record a verdict from the reviewer’s reply without a manifest. (Refs #1703)
