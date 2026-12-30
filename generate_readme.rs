use std::{env, fs, io, path::PathBuf};

fn main() -> io::Result<()> {
    let output = env::args_os()
        .nth(1)
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from("README.md"));
    let template = include_str!("README.template.md");
    fs::write(&output, template.as_bytes())?;
    println!("Generated {} ({} bytes)", output.display(), template.len());
    Ok(())
}
