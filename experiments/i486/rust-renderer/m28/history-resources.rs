#[derive(Clone, Copy, PartialEq)]
enum HistoryMove { Back, Forward }

impl HistoryMove {
    fn opposite(self) -> Self {
        match self {
            Self::Back => Self::Forward,
            Self::Forward => Self::Back,
        }
    }
}

struct HistoryPage {
    url: Url,
    direction: HistoryMove,
    x: u32,
    y: u32,
    zoom: u32,
    page: Session,
}

impl HistoryPage {
    fn bytes(&self) -> usize {
        self.page.body.capacity() + self.page.resources.saved_assets.as_ref()
            .map_or(0, |assets| assets.lock().unwrap().bytes)
    }

    fn origin(&self, zoom: u32) -> (u32, u32) {
        (self.x.saturating_mul(zoom) / self.zoom, self.y.saturating_mul(zoom) / self.zoom)
    }
}

fn retain_response(response: &fetch::Response) -> bool {
    !response.headers.iter().any(|(key, value)| key.eq_ignore_ascii_case("cache-control")
        && value.split(',').any(|directive| directive.trim().eq_ignore_ascii_case("no-store")))
}

type SharedAssets = Arc<Mutex<HistoryAssets>>;

#[derive(Default)]
struct HistoryAssets {
    entries: VecDeque<SavedAsset>,
    bytes: usize,
    limit: usize,
}

struct SavedAsset {
    url: Url,
    kind: u32,
    response: Arc<fetch::Response>,
    bytes: usize,
}

impl HistoryAssets {
    fn contains(&self, url: &Url, kind: u32) -> bool {
        self.entries.iter().any(|entry| &entry.url == url && entry.kind == kind)
    }

    fn get(&mut self, url: &Url, kind: u32) -> Option<Arc<fetch::Response>> {
        let index = self.entries.iter().position(|entry| &entry.url == url && entry.kind == kind)?;
        let entry = self.entries.remove(index)?;
        let response = Arc::clone(&entry.response);
        self.entries.push_back(entry);
        Some(response)
    }

    fn resize(&mut self, limit: usize) {
        self.limit = limit;
        while self.bytes > self.limit {
            let oldest_image = self.entries.iter().position(|entry| entry.kind == 2);
            let entry = self.entries.remove(oldest_image.unwrap_or(0)).unwrap();
            self.bytes -= entry.bytes;
        }
        if self.entries.is_empty() { self.entries.shrink_to_fit(); }
    }

    fn insert(&mut self, url: Url, kind: u32, response: Arc<fetch::Response>) {
        let bytes = response.body.capacity().saturating_add(url.as_str().len())
            .saturating_add(response.final_url.as_str().len()).saturating_add(256);
        if bytes > self.limit || url.as_str().len() > 4096
            || self.entries.iter().any(|entry| entry.url == url && entry.kind == kind)
        {
            return;
        }
        // Reserve space for the newcomer without evicting stylesheets for an
        // image. Keep the actual resident encoded payload within the quota.
        while bytes > self.limit - self.bytes {
            let oldest_image = self.entries.iter().position(|entry| entry.kind == 2);
            let Some(index) = oldest_image.or_else(|| (kind == 1).then_some(0)) else {
                return;
            };
            let old = self.entries.remove(index).unwrap();
            self.bytes -= old.bytes;
        }
        if self.entries.try_reserve(1).is_err() { return; }
        self.entries.push_back(SavedAsset { url, kind, response, bytes });
        self.bytes += bytes;
    }
}

fn set_asset_budget(app: &mut App, limit: usize) {
    app.memory.asset_budget = limit;
    let prior_limit = limit - limit / 4;
    if app.history_page.as_ref().is_some_and(|entry| entry.page.body.capacity() > prior_limit) {
        app.history_page = None;
        app.memory.back = None;
    }
    let used = app.history_page.as_mut().map_or(0, |entry| {
        let body = entry.page.body.capacity();
        let assets = entry.page.resources.saved_assets.as_ref();
        body + assets.map_or(0, |assets| {
            let mut assets = assets.lock().unwrap();
            assets.resize(prior_limit - body);
            assets.bytes
        })
    });
    if let Some(page) = &app.session {
        if let Some(assets) = &page.resources.saved_assets {
            assets.lock().unwrap().resize(limit - used);
        }
    }
}

fn save_departing_page(app: &mut App, conn: &X11Ui, direction: HistoryMove) {
    let Some(mut page) = app.session.take() else { return; };
    let Some(url) = app.displayed_url.take() else { return; };
    if !page.allow_history {
        app.memory.back = None;
        return;
    }
    let (x, y) = conn.visible(app.viewport())
        .or_else(|| app.view.as_ref().map(|view| (view.scroll_x, view.scroll))).unwrap_or((0, 0));
    // Keep the source and original response bytes. The singleton Weststar
    // renderer, decoded textures and pixel bands belong to the live page.
    page.close();
    page.resources.scratch = Vec::new();
    page.resources.final_css_url = None;
    page.resources.css_replay.clear();
    app.history_page = Some(HistoryPage { url, direction, x, y, zoom: app.zoom, page });
}
