# architecture.json

One file holds everything the page draws. The page reads it as it loads; nothing is compiled.

```json
{
  "title": "The Enterprise AI Architecture",
  "checked": "2026-12-07",
  "views": [ { "id": "market", "name": "Full landscape", "about": "..." } ],
  "layers": [
    {
      "id": "data",
      "name": "Data",
      "tagline": "Where the business actually lives.",
      "about": "A few sentences shown on the layer's card.",
      "zones": [
        {
          "id": "systems",
          "name": "Systems of record",
          "items": [
            {
              "id": "salesforce",
              "name": "Salesforce",
              "by": "Salesforce",
              "icon": "salesforce",
              "about": "One sentence on what it does.",
              "url": "https://www.salesforce.com",
              "in": ["market", "aws"]
            }
          ]
        }
      ]
    }
  ],
  "trace": [
    { "layer": "trust", "zone": "aigw", "items": ["cloudflare-aigw"], "title": "The AI gateway checks the call", "say": "One or two sentences." }
  ]
}
```

## Top level

| Field | Needed | Meaning |
| --- | --- | --- |
| `title` | no | Used by the generated documentation. The page's own title is in `index.html`. |
| `checked` | no | The date the product names were last checked, `YYYY-MM-DD`. |
| `views` | yes | The buttons that switch what is shown. The first one is what the page opens on. |
| `layers` | yes | **Bottom to top.** The first layer in the file is the bottom slab. |
| `trace` | no | The steps of "Trace a request", in order. Leave it out and the button does nothing. |

## A view

`id` (used in `?view=` and in every item's `in`), `name` (the button's words, keep it to two), `about` (a tooltip).
Every view must have at least one item in it.

## A layer

| Field | Needed | Meaning |
| --- | --- | --- |
| `id`, `name` | yes | The name is drawn on the slab's sign and in the list. |
| `tagline` | no | One line under the name on the card. |
| `about` | no | A short paragraph on the card. |
| `color` | no | `#rrggbb`. Left out, layers run along the orange-to-purple gradient, bottom to top. |
| `split` | no | `true` draws the layer as two slabs side by side, one per zone. Needs exactly two zones. |
| `zones` | yes | Groups of items within the layer. A layer with one group still has one zone. |

## An item

| Field | Needed | Meaning |
| --- | --- | --- |
| `id` | yes | Unique across the whole file. |
| `name` | yes | Drawn on the tile, on up to two lines. Past about 24 characters it gets small. |
| `by` | no | Who makes it. |
| `about` | no | One sentence, shown when the tile is picked. |
| `url` | no | Opens from the card. |
| `in` | no | The ids of the views it appears in. Left out, it is in the first view only. |
| `icon` | no | A key in `icons.json`. Left out or unknown, the tile shows initials. |
| `mono` | no | The letters to draw when there is no logo (default: the name's initials, two at most). |
| `color` | no | `#rrggbb`: the tile's glow, the colour of its initials, and the tint of a one-colour logo. Left out, the logo's own colour or the layer's colour is used. Very dark colours are lightened to stay readable. |

## A trace step

| Field | Needed | Meaning |
| --- | --- | --- |
| `layer` | yes | The layer the request is in at this step. |
| `zone` | no | Narrows the step to one zone of that layer. |
| `items` | no | Item ids to stop on, in order of preference. The first one present in the current view is used; if none is, the first item of the zone (or layer) is. This is how one trace works across every view. |
| `title` | yes | A few words, shown large. |
| `say` | yes | One or two sentences on what happens here. |

## icons.json

`{ "<slug>": { "svg": "<svg ...>", "mono": true, "hex": "#29b5e8", "ratio": 1 } }`. `mono` logos are drawn in the
item's colour; `hex` is the brand's own colour, used when the item gives none; `ratio` is width over height, so
wide wordmarks are fitted across the tile. Add entries with `scripts/add-icon.mjs` rather than by hand.

## How the page lays it out

Nothing about position is in the file. For the size of the screen, the page picks how many tiles fit across. On a
wide screen a layer's zones stand side by side; on a narrow one they stack front to back. So keep zones to a size a
person can take in (four to sixteen items), and prefer two or three zones per layer to five.
