# M26 present fewer pixels on first paint

The bitmap browser prepares an opaque white canvas and copies document
pixels by rows. This avoids calling the alpha-blending pixel API for each
opaque pixel during composition. X11 uploads the first painted band with
the toolbar and keeps the existing loading screen below it. The final
present still updates the whole window, including the status bar.
Framebuffer and PNG paths continue to receive full surfaces.

The M25 workflow exercises the live X11 presents under a stalled image
response and checks the four frozen document captures for pixel parity.
