const KIB: usize = 1024;
const MEMORY_SAMPLE: Duration = Duration::from_millis(250);

struct BackScreen {
    url: Url,
    viewport: Rect,
    zoom: u32,
    y: u32,
    pixels: Vec<u8>,
    saved_at: Instant,
}

struct RenderMemory {
    back: Option<BackScreen>,
    budget: usize,
    asset_budget: usize,
    parallel_css: bool,
    rows: usize,
    sampled: Option<Instant>,
    limit: usize,
    meminfo: std::path::PathBuf,
}

impl RenderMemory {
    fn new() -> Self {
        Self {
            back: None, budget: 0, asset_budget: 0, parallel_css: false, rows: 0, sampled: None,
            limit: std::env::var("M33_CACHE_KIB").ok().and_then(|s| s.parse::<usize>().ok())
                .unwrap_or(8192).min(8192) * KIB,
            meminfo: std::env::var_os("M33_MEMINFO").map(Into::into)
                .unwrap_or_else(|| "/proc/meminfo".into()),
        }
    }

    fn back_bytes(&self) -> usize {
        self.back.as_ref().map_or(0, |back| back.pixels.capacity())
    }

    fn row_budget(&self) -> usize {
        self.budget.saturating_sub(self.back_bytes())
    }
}

fn meminfo_value(text: &str, key: &str) -> Option<usize> {
    text.lines().find_map(|line| line.strip_prefix(key)?
        .split_whitespace().next()?.parse::<usize>().ok())
}

fn reclaim_render_memory(app: &mut App, force: bool) {
    let memory = &mut app.memory;
    if !force && memory.sampled.is_some_and(|time| time.elapsed() < MEMORY_SAMPLE) {
        return;
    }
    memory.sampled = Some(Instant::now());
    let report = std::fs::read_to_string(&memory.meminfo).unwrap_or_default();
    let total = meminfo_value(&report, "MemTotal:").unwrap_or(16 * 1024);
    let available = meminfo_value(&report, "MemAvailable:")
        .or_else(|| meminfo_value(&report, "MemFree:"));
    // Budget a fraction of the guest's RAM, leaving a margin for the document,
    // temporary decode buffers, and the X server. Reclaimable allocations
    // already charged to the process count toward the available headroom.
    let footprint = memory.rows + memory.back_bytes();
    let reserve = (total / 8).clamp(4 * 1024, 12 * 1024);
    let ceiling = memory.limit.min((total / 24).saturating_mul(KIB));
    let proposed = if let Some(free) = available {
        if free < reserve {
            0
        } else {
            ceiling.min((free - reserve).saturating_mul(KIB).saturating_add(footprint) / 2)
        }
    } else {
        ceiling.min(128 * KIB)
    };
    let old_budget = memory.budget;
    memory.budget = proposed;
    let saved = memory.back_bytes();
    // The snapshot is all-or-nothing. The bands can shrink independently.
    let old_snapshot_under_pressure = memory.budget < old_budget && memory.rows > 0
        && memory.back.as_ref().is_some_and(|back| back.saved_at.elapsed() >= Duration::from_secs(30));
    if saved > memory.budget || old_snapshot_under_pressure {
        if let Some(back) = &mut memory.back { back.pixels = Vec::new(); }
    }
    let old_rows = memory.rows;
    memory.rows = if let Some(page) = &mut app.session {
        page.cache_limit = memory.row_budget();
        let y = app.view.as_ref().map_or(0, |view| view.scroll);
        unsafe { m33_cache_budget(page.doc, page.cache_limit, y as i32) }
    } else {
        0
    };
    if std::env::var_os("M15_PROFILE").is_some()
        && (old_budget != memory.budget || saved != memory.back_bytes() || old_rows != memory.rows) {
        eprintln!("M33 MEMORY available_kib={} budget={} rows={} back={} evicted={}",
                  available.unwrap_or(0), memory.budget, memory.rows, memory.back_bytes(),
                  old_rows.saturating_sub(memory.rows) + saved.saturating_sub(memory.back_bytes()));
    }
    // Encoded responses cost much less than decoded textures or whole screen
    // snapshots. Keep a small replay allowance even after dropping pixel caches.
    let asset_ceiling = (total / 24).saturating_mul(KIB).min(8 * 1024 * KIB);
    let asset_budget = match available {
        Some(free) if free < reserve => (free / 4 * KIB).min(512 * KIB).min(asset_ceiling),
        Some(free) => (free.saturating_mul(KIB) / 4).min(asset_ceiling),
        None => asset_ceiling.min(256 * KIB),
    };
    // Both stylesheet transfers have a two MiB wire budget. Keep the
    // lookahead idle under memory pressure, leaving room for both bodies
    // and the parser's temporary buffers.
    memory.parallel_css = available.is_some_and(|kib| kib >= 16 * 1024)
        && std::env::var_os("M34_CSS_SERIAL").is_none();
    if let Some(page) = &mut app.session {
        page.resources.css_lookahead.enabled = memory.parallel_css;
    }
    set_asset_budget(app, asset_budget);
}

fn save_back_screen(app: &mut App, conn: &X11Ui) {
    app.memory.back = None;
    let Some(url) = app.displayed_url.clone() else { return; };
    let viewport = app.viewport();
    let input = conn.shared.input.lock().unwrap();
    let Some(shown) = input.shown.filter(|shown| shown.viewport == viewport) else { return; };
    let mut x11 = conn.shared.conn.lock().unwrap();
    let area = x11_rect(viewport);
    let mut back = BackScreen {
        url, viewport, zoom: app.zoom, y: shown.y, pixels: Vec::new(),
        saved_at: Instant::now(),
    };
    // Include space for the X11 reply header in the same budget as the rows.
    let capture_bytes = x11.backing_bytes(area).saturating_add(64);
    if capture_bytes <= app.memory.budget {
        let scroll = shown.y as i32;
        if let Some(page) = &app.session {
            app.memory.rows = unsafe {
                m33_cache_budget(page.doc, app.memory.budget - capture_bytes, scroll)
            };
        }
        if let Ok(pixels) = x11.capture_backing(conn.shared.window, area) {
            if pixels.capacity() + app.memory.rows <= app.memory.budget {
                back.pixels = pixels;
                if std::env::var_os("M15_PROFILE").is_some() {
                    eprintln!("M33 BACK_SAVE y={} bytes={}", back.y, back.pixels.capacity());
                }
            }
        }
    }
    app.memory.back = Some(back);
}

fn release_departing_bands(app: &mut App) {
    if let Some(page) = &mut app.session {
        unsafe { m33_cache_budget(page.doc, 0, 0); }
        page.cache_limit = 0;
    }
    app.memory.rows = 0;
}
