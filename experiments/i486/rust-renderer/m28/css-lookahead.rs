type CssResponse = Result<fetch::Response, fetch::FetchError>;
type CssJob = (CssResponse, Vec<(Url, String)>);
const CSS_WIRE_LIMIT: u64 = (CSS_SINGLE_LIMIT + 64 * KIB) as u64;

#[derive(Default)]
struct CssLookahead {
    enabled: bool,
    links: VecDeque<Url>,
    pending: Option<(Url, std::thread::JoinHandle<CssJob>)>,
}

impl CssLookahead {
    fn add(&mut self, url: Url) {
        if self.links.len() < 8 && matches!(url.scheme().as_str(), "http" | "https")
            && !self.links.contains(&url) {
            self.links.push_back(url);
        }
    }

    // Keep the demand fetch and at most one lookahead fetch in flight.
    // The parser consumes the responses in document and import order.
    fn request(&mut self, current: &Url, client: Option<&mut Http1Client>,
               cached: Option<&SharedAssets>) -> Option<CssResponse> {
        self.links.retain(|url| url != current);
        if self.pending.as_ref().is_some_and(|(url, _)| url == current) {
            let (_, worker) = self.pending.take().unwrap();
            let (result, updates) = worker.join().ok()?;
            if let Some(client) = client {
                for (url, value) in updates { client.cookies.set_from_header(&url, &value); }
            }
            return Some(result);
        }
        if self.pending.is_some() { return None; }
        let Some(next) = self.links.pop_front() else { return None; };
        if cached.is_some_and(|cache| cache.lock().unwrap().contains(&next, 1)) {
            return None;
        }
        let mut client = client.as_deref().cloned().unwrap_or_default();
        let request = Request::get(next.clone());
        if let Ok(worker) = std::thread::Builder::new().stack_size(512 * KIB)
            .spawn(move || {
                let mut updates = Vec::new();
                let response = client.fetch_with_wire_limit(&request, Some(CSS_WIRE_LIMIT),
                    |url, value| updates.push((url.clone(), value.into())));
                (response, updates)
            })
        {
            self.pending = Some((next, worker));
        }
        None
    }

    fn finish(&mut self) {
        self.links.clear();
        // A stylesheet made unnecessary by the parser's limits can finish
        // independently after it leaves the lookahead queue.
        self.pending = None;
    }
}
