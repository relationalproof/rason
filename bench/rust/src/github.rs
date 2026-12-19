//! Same Git Tree response, with owned strings or borrowed unescaped strings.
use serde::{Deserialize, Serialize};
use std::borrow::Cow;
use std::hint::black_box;
use std::io;
use std::time::Instant;

#[derive(Deserialize, Serialize)]
pub struct Owned {
    sha: String,
    url: String,
    tree: Vec<OwnedEntry>,
    truncated: bool,
}

#[derive(Deserialize, Serialize)]
struct OwnedEntry {
    path: String,
    mode: String,
    r#type: String,
    sha: String,
    size: Option<u64>,
    url: String,
}

#[derive(Deserialize, Serialize)]
pub struct Borrowed<'a> {
    #[serde(borrow)]
    sha: Cow<'a, str>,
    #[serde(borrow)]
    url: Cow<'a, str>,
    #[serde(borrow)]
    tree: Vec<BorrowedEntry<'a>>,
    truncated: bool,
}

#[derive(Deserialize, Serialize)]
struct BorrowedEntry<'a> {
    #[serde(borrow)]
    path: Cow<'a, str>,
    #[serde(borrow)]
    mode: Cow<'a, str>,
    #[serde(borrow)]
    r#type: Cow<'a, str>,
    #[serde(borrow)]
    sha: Cow<'a, str>,
    size: Option<u64>,
    #[serde(borrow)]
    url: Cow<'a, str>,
}

pub fn measure<'a, T: Deserialize<'a> + Serialize>(data: &'a [u8], count: usize) {
    let Ok(tree) = serde_json::from_slice::<T>(data) else {
        std::process::exit(1);
    };
    if count == 0 {
        serde_json::to_writer(io::stdout().lock(), &tree).unwrap();
        return;
    }
    drop(tree);
    let start = Instant::now();
    for _ in 0..count {
        black_box(serde_json::from_slice::<T>(black_box(data)).unwrap());
    }
    println!("{}", start.elapsed().as_nanos());
}

#[test]
fn cow_only_owns_escaped_input() {
    let data = br#"{"sha":"z","url":"u\u0061","tree":[],"truncated":false}"#;
    let result: Borrowed = serde_json::from_slice(data).unwrap();
    assert!(matches!(result.sha, Cow::Borrowed("z")));
    assert!(matches!(result.url, Cow::Owned(ref s) if s == "ua"));
}

#[cfg(all(test, feature = "peers"))]
#[test]
fn peers_expose_borrowing_and_unescape_strings() {
    let mut data = br#"{"sha":"z","url":"u\u0061","tree":[],"truncated":false}"#.to_vec();
    let sonic = sonic_rs::from_slice::<Borrowed>(&data).unwrap();
    assert!(matches!(sonic.sha, Cow::Borrowed("z")));
    assert_eq!(sonic.url, "ua");
    let simd = simd_json::from_slice::<Borrowed>(&mut data).unwrap();
    assert!(matches!(simd.sha, Cow::Borrowed("z")));
    assert!(matches!(simd.url, Cow::Borrowed("ua")));
}
