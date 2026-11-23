# Hand-check (source: eval/results/20261123-0644.json, model gemma4:e4b)

For each row: open the sample note in `samples/`, check the question against the notes.
Mark **Right?** Y if the marked answer is correct according to the notes AND only one option is correct. Mark **Useful?** Y if it tests something worth knowing for a test.

## A. Questions that PASSED the checker (what students would see)

| # | Note | Question | Marked answer | Right? | Useful? | Comment |
|---|---|---|---|---|---|---|
| 1 | biology-photosynthesis | What is the function of photosynthesis according to the notes? | To turn light energy into chemical energy stored in glucose. |  |  |  |
| 2 | biology-photosynthesis | Where does the Calvin cycle take place? | In the stroma, the fluid around the thylakoids. |  |  |  |
| 3 | biology-photosynthesis | What is the role of chlorophyll? | It absorbs mostly red and blue light and reflects green light, which is why leaves look green. |  |  |  |
| 4 | history-us-constitution | What was a key limitation of the Articles of Confederation regarding financial matters? | Congress could not collect taxes. |  |  |  |
| 5 | history-us-constitution | What was the primary outcome of the Great Compromise? | It created a two-house Congress with proportional and equal representation. |  |  |  |
| 6 | history-us-constitution | Why did many leaders believe the Articles of Confederation were insufficient? | Because the national government could not raise an army to stop Shays' Rebellion. |  |  |  |
| 7 | messy-bio-cell-division | What is the result of mitosis when starting with one diploid cell? | Two genetically identical diploid cells |  |  |  |
| 8 | messy-bio-cell-division | During which phase of the cell cycle does DNA get copied, resulting in each chromosome having two sister chromatids? | S, where DNA gets copied (synthesis) -> each chromosome now has 2 sister chromatids joined at the centromere |  |  |  |
| 9 | messy-bio-cell-division | What is the key difference between meiosis I and meiosis II? | Meiosis I is the reduction division where homologous chromosomes separate, and Meiosis II separates sister chromatids. |  |  |  |
| 10 | messy-chem-bonding | What happens when a metal forms an ionic bond with a nonmetal? | The metal gives electrons to the nonmetal, resulting in ions. |  |  |  |
| 11 | messy-chem-bonding | According to the notes, what is the characteristic of a triple bond compared to a single bond? | Triple bonds are shortest and strongest, and single bonds are longest and weakest. |  |  |  |
| 12 | messy-chem-bonding | What causes metallic materials to be malleable and conduct electricity? | Metal atoms existing in a sea of electrons that move freely. |  |  |  |
| 13 | messy-econ-supply-demand | According to the Law of demand, what is the relationship between price and quantity demanded when all other factors remain constant? | price UP -> quantity demanded DOWN |  |  |  |
| 14 | messy-econ-supply-demand | Which of the following is listed as a factor that causes a shift in demand, according to the notes? | tastes / trends |  |  |  |
| 15 | messy-econ-supply-demand | If the price of a complement, such as ink for printers, rises, what happens to the demand for the related good, the printer? | the demand for printers falls |  |  |  |
| 16 | messy-french-revolution | What event symbolized royal tyranny during the first stage of the revolution? | The Storming of the Bastille, where a crowd attacked the fortress/prison. |  |  |  |
| 17 | messy-french-revolution | What was the purpose of the Committee of Public Safety, which was established in April 1793? | To run the war and the government, acting as a dictatorship in a crisis. |  |  |  |
| 18 | messy-french-revolution | What event is often used by historians as the end of the Revolution? | The overthrow of the Directory by Napoleon and his allies in the Coup of 18 Brumaire. |  |  |  |
| 19 | messy-gov-federalism | According to the notes, what is the defining characteristic of federalism? | Power is split between the national govt and the states. |  |  |  |
| 20 | messy-gov-federalism | Which type of federalism is described as a "marble cake" where the levels of government work together and mix? | Cooperative federalism, which began with the New Deal. |  |  |  |
| 21 | messy-gov-federalism | What power is described as being left to the states by the 10th Amendment? | Reserved powers, such as running elections and issuing licenses. |  |  |  |
| 22 | psychology-memory | According to the Atkinson-Shiffrin model, what is the characteristic duration of information held in sensory memory? | for less than a few seconds |  |  |  |
| 23 | psychology-memory | What does the concept of chunking allow people to do regarding short-term memory? | group items into meaningful units, lets people hold more information in short-term memory |  |  |  |
| 24 | psychology-memory | Which type of long-term memory involves skills and habits that are performed without conscious effort? | Implicit (non-declarative) memory |  |  |  |

## B. Questions the checker REMOVED, from all eval runs (was the checker right?)

| # | Note | Question | Marked answer | Checker's reason | Checker right to remove? | Comment |
|---|---|---|---|---|---|---|
| 1 | messy-chem-bonding | What characteristic describes metallic bonds? | Electrons are shared unequally between two nonmetals | correct answer not supported by the quoted passage (match 17%) |  |  |
| 2 | messy-chem-bonding | What determines the shape of a molecule according to VSEPR theory? | The electronegativity difference between the bonded atoms | correct answer not supported by the quoted passage (match 0%) |  |  |
| 3 | messy-chem-bonding | What determines the shape of a molecule according to VSEPR theory? | the electronegativity difference between the atoms involved | correct answer not supported by the quoted passage (match 0%) |  |  |
| 4 | biology-photosynthesis | What is the role of chlorophyll in relation to leaf color? | It is a pigment that absorbs mostly red and blue light and reflects green light. | a different option fits the notes better than the marked answer (It absorbs green light and reflects red and blue light.) |  |  |
| 5 | psychology-memory | What does chunking allow people to do regarding short-term memory? | improve memory more than simply rereading notes | correct answer not supported by the quoted passage (match 33%) |  |  |
| 6 | psychology-memory | When old information makes it harder to learn new information, this is an example of what type of interference? | retroactive interference | a different option fits the notes better than the marked answer (proactive interference) |  |  |
| 7 | history-us-constitution | What was a key limitation of the Articles of Confederation regarding economic matters? | Congress could not establish a national court system | a different option fits the notes better than the marked answer (Congress could not regulate trade between states) |  |  |
| 8 | messy-bio-cell-division | What is the primary difference in the number of divisions between Mitosis and Meiosis? | Mitosis has one division, whereas Meiosis has two rounds of division. | correct answer not supported by the quoted passage (match 0%) |  |  |
| 9 | messy-french-revolution | What was the primary issue regarding the tax system in the Old Regime? | The 3rd Estate paid most of the taxes, while those with money didn't pay. | correct answer not supported by the quoted passage (match 33%) |  |  |
| 10 | messy-french-revolution | What was the main difference between voting by ORDER and voting by HEAD during the Estates-General? | Voting by order meant each estate received one vote, causing the 3rd estate to always lose 2-1. | a different option fits the notes better than the marked answer (Voting by head allowed the 3rd estate to always lose 2-1.) |  |  |

Checked by: ______  Date: ______
