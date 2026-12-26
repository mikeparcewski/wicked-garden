category: fixed
The draft check now finds the name of a private request or conversation file when other characters touch it, when invisible characters are inside it, or when an element with the `hidden` attribute splits it. It can still miss a name split by an element hidden with CSS. (Refs #1768)
