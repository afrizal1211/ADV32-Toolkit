# Confidence levels

Every detection and every context interpretation carries a level, so a reader
can tell a fact from a guess.

| Level | Meaning |
| --- | --- |
| `confirmed` | The bytes prove the claim: a magic number matched, a structure was walked end to end, or the profile's context rule applied. |
| `probable` | Two independent signals agree but one assumption remains. A script whose label table and version prefix line up but whose extension is not `.MES` is probable. |
| `candidate` | One signal only. A `.CRX` extension with no matching magic number is a candidate. |
| `unknown` | Nothing matched. The file is listed with its size so it can be researched. |

## Where levels appear

- The scanner records one level per file.
- The MES reader records `confirmed` on a command interpreted by a context rule
  and leaves the flat classification on everything else.
- A graphics file that will not decode is a parse failure, not a confidence
  level. Every shipping CRX in the reference game decodes, so a failure now
  means the file is damaged or was produced by a different toolchain.

## Why it matters

A translator needs to know which rows are safe to edit. A `confirmed` dialogue
row can be translated and rebuilt. A `candidate` file is a research target, and
rewriting it risks corrupting the game in a way that is not obvious until the
scene is reached.
