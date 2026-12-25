category: fixed
The draft contrast check judges SVG text by its `fill`, so white text on a white page now fails. SVG text that is readable on only some of the shapes drawn before it is UNVERIFIED, no longer a pass. A single badge glyph such as a circled digit no longer fails the print-size floor. (Fixes #1710)
