// Renders an SVG to a transparent PNG (GJS, needs librsvg). From browser-extension/icons:
//   gjs source/render.js source/icon-tiny.svg 16 icon16.png
//   gjs source/render.js source/icon-small.svg 32 icon32.png
//   gjs source/render.js source/icon.svg 48 icon48.png
//   gjs source/render.js source/icon.svg 128 icon128.png
imports.gi.versions.Rsvg = '2.0';
const { Rsvg, GLib } = imports.gi;
const Cairo = imports.cairo;
const [svg, size, out] = ARGV;
const h = Rsvg.Handle.new_from_file(svg);
const surf = new Cairo.ImageSurface(Cairo.Format.ARGB32, +size, +size);
const cr = new Cairo.Context(surf);
h.render_document(cr, new Rsvg.Rectangle({ x: 0, y: 0, width: +size, height: +size }));
surf.writeToPNG(out);
