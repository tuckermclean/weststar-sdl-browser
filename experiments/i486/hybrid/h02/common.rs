// SPDX-License-Identifier: GPL-3.0-or-later
// Shared H02 benchmark-only functions, included in both disposable entrypoints.
fn h02_open() -> Result<protolith::fbdev::Framebuffer, String> {
    let fb = protolith::fbdev::Framebuffer::open().map_err(|e| e.to_string())?;
    let i = fb.info();
    if (i.width, i.height) != (640, 480) || i.bits_per_pixel != 16 {
        return Err(format!("H02 unexpected framebuffer {:?}", i));
    }
    eprintln!("H02_FB width={} height={} bpp={} stride={}", i.width, i.height, i.bits_per_pixel, i.stride);
    Ok(fb)
}
fn h02_frame(fb: &mut protolith::fbdev::Framebuffer, surface: MemSurface,
             stage: &str, start: std::time::Instant, rgb: [u8; 3]) -> Result<(), String> {
    let frame = protolith::Frame::rgba8(surface.bytes(), 640, 480).map_err(|e| e.to_string())?;
    fb.present(&frame).map_err(|e| e.to_string())?;
    let elapsed = start.elapsed().as_micros();
    // Validate the very surface submitted to the actual framebuffer, outside
    // the timed interval. This catches blank or unscrolled output.
    let count = surface.bytes().chunks_exact(4).filter(|p| p[..3] == rgb).count();
    eprintln!("H02_PHASE stage={} elapsed_us={} marker_pixels={}", stage, elapsed, count);
    if count < 20000 { return Err(format!("H02 {} marker missing: {}", stage, count)); }
    drop(surface);
    // Keep the retained page and backend alive for the RSS sampler.
    std::thread::sleep(std::time::Duration::from_millis(100));
    Ok(())
}
