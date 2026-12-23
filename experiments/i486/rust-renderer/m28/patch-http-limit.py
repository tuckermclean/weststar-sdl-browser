"""Bound each stylesheet response before a second HTTP request can overlap it."""
from pathlib import Path
import sys

http = Path(sys.argv[1])
source = http.read_text()


def edit(old, new):
    global source
    if source.count(old) != 1:
        raise SystemExit(f"{http}: expected one occurrence of {old!r}")
    source = source.replace(old, new)


edit("""    fn fetch(&mut self, request: &Request) -> Result<Response, FetchError> {
        let mut url""", """    fn fetch(&mut self, request: &Request) -> Result<Response, FetchError> {
        self.fetch_with_wire_limit(request, None, |_, _| {})
    }
}

impl Http1Client {
    /// Limit wire bytes per hop and report cookie updates in redirect order.
    pub fn fetch_with_wire_limit(
        &mut self, request: &Request, wire_limit: Option<u64>,
        mut cookie_update: impl FnMut(&Url, &str),
    ) -> Result<Response, FetchError> {
        let mut url""")
edit("send_one(&url, method, &extra_headers, &body, cookie_header.as_deref())?",
     "send_one(&url, method, &extra_headers, &body, cookie_header.as_deref(), wire_limit)?")
edit("                self.cookies.set_from_header(&url, value);",
     "                self.cookies.set_from_header(&url, value);\n                cookie_update(&url, value);")
edit("""    cookie_header: Option<&str>,
) -> Result<RawResponse, FetchError> {""", """    cookie_header: Option<&str>,
    wire_limit: Option<u64>,
) -> Result<RawResponse, FetchError> {""")
edit("exchange(&mut stream, &request_bytes, true)", "exchange(&mut stream, &request_bytes, true, wire_limit)")
edit("exchange(&mut stream, &request_bytes, false)", "exchange(&mut stream, &request_bytes, false, wire_limit)")
edit("""    half_close: bool,
) -> Result<RawResponse, FetchError> {""", """    half_close: bool,
    wire_limit: Option<u64>,
) -> Result<RawResponse, FetchError> {""")
edit("""    read_response(stream)
}""", """    if let Some(limit) = wire_limit {
        let mut limited = stream.take(limit);
        let response = read_response(&mut limited)?;
        if limited.limit() == 0 {
            return Err(FetchError::Protocol("stylesheet response exceeded wire budget".into()));
        }
        Ok(response)
    } else {
        read_response(stream)
    }
}""")
http.write_text(source)
