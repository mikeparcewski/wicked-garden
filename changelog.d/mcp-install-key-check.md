category: fixed
The MCP server install plan says when it could not check whether another server already uses the key, in every choice and as `key_check`. An install whose registry answers the check with any error, a 404 included, is refused before anything is written, and a key that cannot be checked right before the save is not saved. (Refs #1718)
