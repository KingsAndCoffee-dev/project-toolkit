# Patterns

Working, tested code for sections that drop into a page without breaking it. Every block with a
`// src/...` path comment on its first line compiles under strict TypeScript, renders in a browser,
and passes `scripts/sectioncheck.mjs` (including its hostile-host test) in this skill's own test.

| Pattern | File | Reach for it when |
|---|---|---|
| The drop-in contract: tokens, scoped resets, names, files | `scoping.md` | Always, first |
| A worked footer: sign-up, link columns, wordmark, legal row | `footer.md` | Footers (20 of the shelf's 31 sections) |
| A worked pricing section: computed prices, a real billing switch | `pricing.md` | Pricing and plan comparison |
| Motion: scroll-driven entrances that always finish, and a call-to-action band | `motion.md` | Anything that animates as it arrives |
| Forms that are honest about where data goes | `forms.md` | Sign-ups, contact, waitlists |
| Layout: fluid first, a scaled poster only with a phone layout | `layout.md` | Deciding how a section adapts to width |
| What goes in each section type, and the rules for brands and proof | `anatomy.md` | Writing the content |

## Building a new section

1. **Name it and pick a prefix** (two or three letters, unused in the host).
2. **Write `content.ts` first**: every word and link (`anatomy.md`).
3. **Start the stylesheet from the skeleton** in `scoping.md`: tokens on `:where(.xx)`, the scoped
   resets, then the section's own rules, all prefixed.
4. **Lay it out fluid** with container queries (`layout.md`); add motion last (`motion.md`).
5. **Check it** inside a hostile host with `scripts/sectioncheck.mjs`.
