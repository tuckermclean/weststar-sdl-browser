# M25 load images on demand in X11

Normal loading calls the image fetcher synchronously from layout. The X11
window cannot present text or process scrolling while these requests finish.
The M18 preview can present text sooner, but it then rebuilds the document
and still downloads every image before it handles input.

Run the experimental path with
`M25_VISIBLE_IMAGES=1 ./stele-bitmap --trusted-network --x11 URL`.
Images with fixed computed width and height can reserve space without a
network request. Painting queues an image when its box intersects the
current clip. One background worker fetches and decodes eligible images,
so the UI can keep scrolling and memory holds only one additional image's
working set at a time. The X11 thread installs the finished image and
repaints without a second layout. A result from an obsolete document is
discarded using a per-request ticket.

Images that can change intrinsic layout and CSS background images still use
the original loading path. This prototype retains the existing image cache
limits and repaints the viewport after an image becomes available.

The live X11 test holds the first image response, reads the actual window
and scrolls to a second image. It checks that the second request waits for
both visibility and the available worker, the finished viewport matches an
eager capture, and the document opens and lays out once.

## Early 486DX2 processors

An Intel 486DX2 configured without CPUID in 86Box reached page loading
and trapped inside Rust's runtime x86 feature detector. The i486 build
selects the portable JPEG and PNG routines and checks that the linked
browser contains no CPUID instruction. These routines still decode the
original encoded images and validate their checksums.
