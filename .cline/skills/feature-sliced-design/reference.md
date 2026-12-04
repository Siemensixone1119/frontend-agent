## Decision tree

1. **Owned by one slice?** Keep it in that slice, next to the segment that
   consumes it. A presentation asset usually lands in `ui/`; one coupled to
   domain logic can live in `model/`.
2. **Must several consumers share one authoritative copy (a logo, the
   placeholder icon)?** Put it with the shared module that owns it, which
   for a presentation asset is `shared/ui/`. Two assets that merely look
   alike today and will change for their own reasons stay local.
3. **Global stylesheet, font, or app-level resource?** Place it in the
   `app/` layer, by convention `app/styles/` and `app/fonts/`.
4. **Served as-is (favicon, robots.txt)?** Use the framework's
   `public/` folder. The `public/` folder is not part of FSD and does not
   conflict with FSD layers.
