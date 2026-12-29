# hushArts

## Publish

    ./publish.sh

First time only, install GitHub's tool before it: `brew install gh`

## Add a painting

Put the photo in `paintings/`, named like this, and run `./publish.sh`:

    Gilded Tide, textured, 30x40 cm, 240 EUR.jpg

| You want | File name |
| --- | --- |
| The style | `blended` or `textured`, which also sets how the paint behind it behaves |
| Price on request | leave the price out |
| Mark as sold | add `, sold` |
| A second photo | `Gilded Tide (2).jpg` |
| Choose the order | start with a number: `03 Gilded Tide, ...` |

Tell its story in a text file with the same title, `Gilded Tide.txt`.
First line: the material. Lines after it: the story.

From a phone: open the `paintings` folder on github.com, choose Add file > Upload files, and commit.
The site rebuilds by itself, and the colours of the living paint are read from the new photo.

Crop the first photo to the edges of the canvas and always give the size, because the site hangs it
in a room at its real size. Photos are only resized. Their colours are never changed.
JPG, PNG, WebP and iPhone HEIC all work. About 2500 pixels is ideal; the repository is public.

## Change the rest

| What | Where |
| --- | --- |
| Making-of pictures | `making/`, in order, the file name is the caption |
| Email, Instagram, domain, address | `site.json` |
| Promises such as a signed certificate or free returns | `site.json`: `"promises": ["Signed certificate", "14-day returns"]` |
| Page text | `build.py`, function `home` |
| Commission colours | `build.py`, `TONES` |
| Type, spacing, layout | `assets/style.css` |
| The living paint | `assets/paint.js` |
