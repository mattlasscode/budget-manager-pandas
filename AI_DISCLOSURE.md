# AI disclosure

I used a generative AI tool only for non-determinant support tasks, such as checking syntax and wording of some sentences. It did not decide the design, and the validation rules, the pandas analysis, the tests and the sample data are my own work.

I ran the tests and every command in the README myself. Two checks I did by hand:

1. **Category share.** Input: `data/sample_transactions.csv`. Expected: rent is 3 x 950.00 = 2850.00, EUR expenses are 3556.35, so 2850 / 3556.35 = 80.14 %. Actual output: 80.14. No correction needed.
2. **Invalid row handling.** Input: `data/sample_invalid.csv` with 16 rows. Expected: 3 valid rows (T001, the first T002, T015) and 13 invalid rows, each with its own reason. Actual output: 3 valid and 13 invalid. The first version of my duplicate check also flagged a second row when the first one with that id was already invalid, so I changed it to only compare rows that passed every other check, and added a test for it.
