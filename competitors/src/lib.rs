//! gimli's side of compare.cinch. The loops are here and not in Cinch, so gimli pays for no call
//! through the route but one per timed case.
pub mod clocks;

use gimli::{DebugAbbrev, DebugInfo, DebugLine, DebugLineOffset, DebuggingInformationEntry, EndianSlice, Format, LittleEndian};
use std::hint::black_box;

/// The rounds a launch makes: `PORTBENCH_ROUNDS`, else `default`.
pub fn rounds(default: i64) -> i64 {
    clocks::portbench_rounds(default)
}

/// The sections read, whole.
pub struct Work {
    line: Vec<u8>,
    info: Vec<u8>,
    abbrev: Vec<u8>,
}

pub fn work(line: &[u8], info: &[u8], abbrev: &[u8]) -> Work {
    Work { line: line.into(), info: info.into(), abbrev: abbrev.into() }
}

/// Every row of every line table: how many there are, and the sum of their line numbers.
pub fn lines(w: &Work) -> gimli::Result<i64> {
    let section = DebugLine::new(&w.line, LittleEndian);
    let (mut at, mut sum) = (0, 0);
    while at < w.line.len() {
        let program = section.program(DebugLineOffset(at), 8, None, None)?;
        let h = program.header();
        at += h.unit_length() + if h.format() == Format::Dwarf64 { 12 } else { 4 };
        let mut rows = program.rows();
        while let Some((_, row)) = rows.next_row()? {
            sum += 1 + black_box(row).line().map_or(0, |l| l.get()) as i64;
        }
    }
    Ok(sum)
}

/// Every entry of every unit with all its attributes: how many attributes there are, and the sum of
/// the entries' offsets within the section.
pub fn entries(w: &Work) -> gimli::Result<i64> {
    let info = DebugInfo::new(&w.info, LittleEndian);
    let shapes = DebugAbbrev::from(EndianSlice::new(&w.abbrev, LittleEndian));
    let mut units = info.units();
    let (mut at, mut sum) = (0, 0);
    while let Some(h) = units.next()? {
        let table = h.abbreviations(&shapes)?;
        let mut raw = h.entries_raw(&table, None)?;
        let mut e = DebuggingInformationEntry::null();
        while !raw.is_empty() {
            if raw.read_entry(&mut e)? {
                sum += (at + e.offset().0 + black_box(&e).attrs().len()) as i64;
            }
        }
        at += h.length_including_self();
    }
    Ok(sum)
}

/// The same sum with no entry kept: each attribute is handed on when it is read.
pub fn attributes(w: &Work) -> gimli::Result<i64> {
    let info = DebugInfo::new(&w.info, LittleEndian);
    let shapes = DebugAbbrev::from(EndianSlice::new(&w.abbrev, LittleEndian));
    let mut units = info.units();
    let (mut at, mut sum) = (0, 0);
    while let Some(h) = units.next()? {
        let table = h.abbreviations(&shapes)?;
        let mut raw = h.entries_raw(&table, None)?;
        while !raw.is_empty() {
            let offset = raw.next_offset().0;
            if let Some(shape) = raw.read_abbreviation()? {
                sum += (at + offset) as i64;
                for spec in shape.attributes() {
                    black_box(raw.read_attribute(*spec)?);
                    sum += 1;
                }
            }
        }
        at += h.length_including_self();
    }
    Ok(sum)
}
