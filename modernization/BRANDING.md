# Climate Care branding

The [Climate Care website](https://climatecareafrica.org/) supplies the default identity for the modern MapMyTree deployment. Keep uploaded map-specific logos intact.

| Asset | Source | Local file under `overlay/opentreemap/treemap/static/climatecare/` |
| --- | --- | --- |
| Header logo | [Original PNG](https://climatecareafrica.org/wp-content/uploads/2022/02/Logo2.png) | `Logo2.png` |
| Leaf icon | [Original PNG](https://climatecareafrica.org/wp-content/uploads/2022/02/cc-150x150.png) | `cc.png` |

The [site stylesheet](https://climatecareafrica.org/wp-content/uploads/elementor/css/post-8.css) uses Rubik, green `#006738`, orange `#F15C2B` and charcoal `#303035`. The app theme is in `overlay/assets/css/sass/_base.scss`. The public map link is styled in `overlay/opentreemap/treemap/templates/treemap/landing.html`.

After refreshing the assets, rebuild the staging frontend and collect static files. Verify the logo and Explore Map link at mobile and desktop widths before release.
