category: fixed
The MCP server install plan says when it could not check whether another server already uses the key, in every choice and as `key_check`. The install itself refuses before it writes anything when the registry answers that check with an error, a 404 included, and does not save a key it could not check right before the save. (Refs #1718)
