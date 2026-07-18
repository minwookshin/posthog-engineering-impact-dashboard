# Dashboard design system

The interface uses the supplied Codex tokens inside a Linear-inspired product shell:

- Dim `#F7F7F8` navigation and a white primary work surface
- One continuous ranking/detail split instead of detached dashboard cards
- Dense, border-led rows with `#E5F3FF` as the selected state
- Self-hosted Inter Variable at 14px, with 10-12px supporting text and a 20px view title
- Regular-weight Phosphor icons at 11-15px with no decorative icon containers
- Inter with tabular numerals for metrics; monospace is limited to compact identifiers
- Plain text portfolios and confidence dots instead of badge-heavy score treatments
- Warning `#FFF3CC` and danger `#FFEBEB` are the only Attio background colors retained
- 150ms opacity and position transitions, reduced to fades when reduced motion is requested

Primary tokens live in `src/styles.css`. The desktop view is tuned for 1440×900, uses the full canvas without persistent footers, and changes to a stacked layout below 980px.
