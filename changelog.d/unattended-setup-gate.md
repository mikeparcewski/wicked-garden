category: fixed
An unattended Claude Code job, such as `claude -p`, is no longer held when garden's setup was never finished. Before, the prompt hook held the prompt, and Claude Code ended with success although no work was done. The job now runs without garden's steering. A person in a session is still asked to finish setup.
