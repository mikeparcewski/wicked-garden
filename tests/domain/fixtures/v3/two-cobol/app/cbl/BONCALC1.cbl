       IDENTIFICATION DIVISION.
       PROGRAM-ID. BONCALC1.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT BON-FILE ASSIGN TO INFILE.
       DATA DIVISION.
       FILE SECTION.
       FD  BON-FILE.
       01  PAY-LINE                PIC X(80).
       WORKING-STORAGE SECTION.
       COPY PAYREC.
       01  WS-EOF                  PIC X VALUE 'N'.
       PROCEDURE DIVISION.
       MAIN-PARA.
           OPEN INPUT BON-FILE
           PERFORM BONUS-PARA UNTIL WS-EOF = 'Y'
           CLOSE BON-FILE
           GOBACK.
       BONUS-PARA.
           READ BON-FILE INTO PAY-RECORD
               AT END MOVE 'Y' TO WS-EOF
           END-READ
           IF PAY-HOURS > 50
               COMPUTE PAY-AMOUNT = PAY-RATE * 50
                   + PAY-RATE * 2 * (PAY-HOURS - 50)
           ELSE
               COMPUTE PAY-AMOUNT = PAY-RATE * PAY-HOURS
           END-IF.
