# hushArts

## Publish

    ./publish.sh

First time only, install GitHub's tool before it: `brew install gh`

## Add a painting

Put the photo in `paintings/`, named like this, and run `./publish.sh`:

    Title, 60x80 cm, 240 EUR.jpg

| You want | File name |
| --- | --- |
| Price on request | `Title, 60x80 cm.jpg` |
| Mark as sold | `Title, 60x80 cm, 240 EUR, sold.jpg` |
| A second photo | `Title (2).jpg` |
| Choose the order | `01 Title, 60x80 cm.jpg` |

From a phone or without a terminal: open the `paintings` folder on github.com, choose
Add file > Upload files, and commit. The site rebuilds by itself.

Crop the first photo to the edges of the canvas and always give the size: the site hangs that photo
in a room at its real size.
Use the extra photos for a close-up of the texture and the canvas edge.
Photos are only resized. Their colours are never changed.
JPG, PNG, WebP and iPhone HEIC all work.

The repository is public, so upload photos of about 2500 pixels rather than full camera originals.

## Change the text

Contact details and domain: `site.json`. Page text: `build.py`. Colours: top of `assets/style.css`.
