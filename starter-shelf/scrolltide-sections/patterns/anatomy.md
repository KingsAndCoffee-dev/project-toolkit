# What goes in each section

The shelf's 31 sections: 20 footers, 4 contact, 4 features, 2 calls to action, 1 pricing. Each
type has a job, and a few parts it can't do without.

| Section | Its job | Must have | Often has |
|---|---|---|---|
| **Footer** | End the page and route people on | Brand, the key links grouped (2–4 columns), legal links, copyright | A sign-up, a contact line, a big wordmark, "back to top" |
| **Contact** | Turn interest into a message | One clear way to reach you (a form or an address), what happens next, a response time | Office or time zone, a second channel, a short FAQ |
| **Pricing** | Let someone choose | Plans with what they include, price and what it's per, the billing period | A billing switch, one featured plan, a comparison table, a guarantee |
| **Features** | Explain what it does | 3–6 features, each with a title that says the outcome and one line on how | A visual per feature, a link to the details |
| **Call to action** | Ask for the one next step | One sentence worth acting on, one primary action | A softer secondary link, a line of proof |
| **Testimonials** | Show that real people use it | Real quotes, real names and roles, permission to use them | Photos, company logos, the result they got |
| **FAQ** | Answer the objections | Real questions people ask, short direct answers | Disclosure rows (`<details>`), a contact link at the end |
| **Logos** | Borrow trust | Customers who agreed to be shown | A count ("Trusted by 1,200 teams" only if true) |

## Words

- **Every word lives in the section's `content.ts`**, so a rebrand is one file and nothing is
  hard-coded in markup.
- **Headings say the outcome**, not the category: "Pick the plan that fits the team you have today",
  not "Pricing".
- **Buttons say what happens:** "Start a 14-day trial", "Book a call", never "Submit" or "Learn more".
- **Numbers with units:** "Email support, one business day", "Version history, 90 days".

## Brands, people and proof

- **Invented brand names must not be real companies.** When our own shelf first shipped 18 contact
  and footer sections, about half of their mock brand names, and half of the first replacements,
  turned out to belong to real companies. Pick a coined word, search it with "company" and
  "software" before you use it, and mark it as a placeholder in the content file.
- **Placeholder emails and URLs use `.example`** (`hello@quillmere.example`, `https://quillmere.example`):
  a domain reserved for documentation, so a demo never links or emails a real business.
- **Never invent testimonials, customer counts, logos, ratings or prices for a real product.** On a
  real site those come from the user. If they're missing, use a clearly marked placeholder
  (`{{testimonial}}`), not a plausible fake.
- **No real company logos** in a demo's "trusted by" row unless the user supplied them with permission.

## Accessibility

- One `<h2>` per section (its title), `<h3>` for the parts inside, never skipping levels.
- A section with a heading is a `<section aria-labelledby>`; a footer is a `<footer>`; link groups
  inside a footer are a `<nav aria-label="Footer">`.
- Links that look like buttons and buttons that look like links still use the right element:
  navigation is `<a href>`, actions are `<button>`.
- Text over imagery meets 4.5:1 contrast; check it where the picture is brightest.
