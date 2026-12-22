use std::io::Cursor;

use super::{check_pixel_cap, Decode, DecodeError, Frame, RgbaImage, MAX_DECODE_PIXELS};

pub(super) fn is_webp(bytes: &[u8]) -> bool {
    bytes.starts_with(b"RIFF") && bytes.get(8..12) == Some(b"WEBP")
}

pub struct WebpDecoder;

impl Decode for WebpDecoder {
    fn decode(&self, bytes: &[u8]) -> Result<Vec<Frame>, DecodeError> {
        if !is_webp(bytes) {
            return Err(DecodeError::NotThisFormat);
        }

        let malformed = |error: image_webp::DecodingError| {
            DecodeError::Malformed(format!("WebP: {error}"))
        };
        let mut decoder = image_webp::WebPDecoder::new(Cursor::new(bytes)).map_err(malformed)?;
        let (width, height) = decoder.dimensions();
        check_pixel_cap(width, height)?;
        decoder.set_memory_limit(MAX_DECODE_PIXELS as usize * 8);

        let length = decoder
            .output_buffer_size()
            .ok_or_else(|| DecodeError::Unsupported("WebP pixel buffer too large".into()))?;
        let pixel_count = width as usize * height as usize;
        let mut pixels = vec![0; pixel_count * 4];
        // For an animation the upstream decoder returns its first frame.
        decoder.read_image(&mut pixels[..length]).map_err(malformed)?;
        if !decoder.has_alpha() {
            // Expand RGB into the existing allocation, from the end so the
            // remaining input is still intact.
            for index in (0..pixel_count).rev() {
                pixels.copy_within(index * 3..index * 3 + 3, index * 4);
                pixels[index * 4 + 3] = 255;
            }
        }
        Ok(vec![Frame {
            image: RgbaImage { width, height, pixels },
            delay_ms: 0,
        }])
    }
}
