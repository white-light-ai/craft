# Changing what people see

The project's own design document and references come before this file (U-02). Follow the steps in order.

## 1. Study the real thing

- Run it. Go to the screen the way a person does, and one step further: what do they do next?
- `seniorhand why <word>` for earlier corrections. Read the reference the project names for this kind of screen.
- Save the present state: `seniorhand measure <address> --save before`. Add `--in "<selector>"` for one part.
- Write in the task file: what should the eye find first, what must stay as it is, also small things that look accidental.

## 2. Decide

- One sentence each: the main action, what is secondary, how dense, what happens on error.
- Correction ("2 px closer", "less bold"): change only that (U-01). Skip the rest of this step.
- New layout and no reference: sketch two with the same real content, choose with reasons, and mark it `proposal`. The owner approves looks, you do not.

## 3. Build

- Extend the component that exists (D-02). Tokens, not numbers.
- Every state: loading, empty, one, many, long words, error, success, disabled. Light and dark. Narrow and wide. Keyboard.

## 4. Compare

- `seniorhand measure <address> --against before`. Each line that changed is either what was asked or a mistake.
- Neighbours with the same style must not have changed. Never save a new "before" to make a difference disappear.

## 5. Use it

- Do the task to the end, then again with trouble: `--do "lose:POST /path"`, `--do "fail:POST /path"`, `--do "slow:GET /path"`. After each: does the screen say what is true, is the typed text still there, can the person go on?

## 6. Say what you know

- "Measured", "saw a picture", "nobody looked" are three different things (U-03). Say which. If your tools can open a picture,
  take one with `--shot NAME.png`, open it, and still report the numbers. Delete it afterwards.
- Corrected? `seniorhand learn`, with before, after, the reason, and how far it goes.

## Two examples, both right

`examples/operations.html` and `examples/first-setup.html` each have a good and a poor version of the same content. They teach a method. They are nobody's taste and no template.

| | Operations list | First-time setup |
| --- | --- | --- |
| Who | Works in it all day, compares rows | Sees it once, unsure |
| Eye goes first to | The one row that needs action | The one next step |
| Density | High: small rows, columns line up, numbers to the right | Low: one question at a time |
| Poor version fails because | Every row is coloured, so none stands out. Cards need four screens for twelve rows | Nine fields at once, three equal buttons, no word on what happens next |
| Would be wrong if swapped | One row at a time makes comparing impossible | A dense table makes a new person stop |
