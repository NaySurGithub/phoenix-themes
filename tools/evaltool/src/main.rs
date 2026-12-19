//! Reads each `.theme.css` given on the command line with Sunbird's parser and
//! prints one JSON line per file: its header and the colors it resolves to in
//! Discord's dark and light modes.

use phoenix_themes::{ThemeMode, ThemeSpec};
use serde_json::{Map, Value, json};

fn opt(value: Option<&String>) -> Value {
    value.map_or(Value::Null, |s| Value::String(s.clone()))
}

fn main() {
    for path in std::env::args().skip(1) {
        let css = match std::fs::read_to_string(&path) {
            Ok(css) => css,
            Err(err) => {
                println!("{}", json!({ "file": path, "error": err.to_string() }));
                continue;
            }
        };
        let spec = ThemeSpec::parse_css(&css);
        let mut modes = Map::new();
        for (label, mode) in [("dark", ThemeMode::Dark), ("light", ThemeMode::Light)] {
            let palette = spec.resolve(mode);
            let tokens: Map<String, Value> = palette
                .tokens
                .iter()
                .map(|(name, color)| (name.clone(), Value::String(color.to_hex())))
                .collect();
            modes.insert(label.to_owned(), Value::Object(tokens));
        }
        let meta = &spec.meta;
        println!(
            "{}",
            json!({
                "file": path,
                "name": meta.name,
                "description": opt(meta.description.as_ref()),
                "author": opt(meta.author.as_ref()),
                "version": opt(meta.version.as_ref()),
                "source": opt(meta.source.as_ref()),
                "has_shader": spec.has_shader,
                "params": meta.params.len(),
                "modes": modes,
            })
        );
    }
}
