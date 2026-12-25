//! What gimli reads in a directory of raw sections (`line`, `abbrev`, `info`, and `str`,
//! `line_str`, `str_offsets` and `addr`, which attributes refer to), written as testee.cinch writes it: every line table, then every unit with its entries. gimli reads units of
//! versions 2 and 3, and counts from 0 where a unit does not say where its numbered strings (from
//! version 5) and addresses count from; this library refuses both, so this program does too, and ends each such
//! line with OWN: the answer is not gimli's.

use gimli::{AttributeValue as V, DebugAbbrev, DebugAddr, DebugAddrBase, DebugInfo, DebugLine, DebugLineOffset, DebugLineStr, DebugStr, DebugStrOffsets, DebugStrOffsetsBase, EndianSlice, Format, Reader, RunTimeEndian, UnitType};
use std::fmt::Write as _;
use std::io::Write as _;

/// Marks a line whose refusal is this program's and not gimli's.
const OWN: &str = " (not gimli)";

type R<'a> = EndianSlice<'a, RunTimeEndian>;

/// The variant's name, and its number unless that is gimli's own token for a position.
fn error(e: gimli::Error) -> String {
    let text = format!("{e:?}");
    let name = text.split('(').next().unwrap().to_string();
    let number: String = text.chars().skip(name.len()).filter(|c| c.is_ascii_digit()).collect();
    if number.is_empty() || name == "UnexpectedEof" { name } else { format!("{name}({number})") }
}

fn hex(b: &[u8]) -> String {
    b.iter().fold(String::new(), |mut s, x| { let _ = write!(s, "{x:02x}"); s })
}

fn bits(f: Format) -> u8 {
    match f { Format::Dwarf32 => 32, Format::Dwarf64 => 64 }
}

fn name(v: V<R>) -> String {
    match v {
        V::String(s) => format!("text {}", hex(&s)),
        V::DebugStrRef(o) => format!("str {}", o.0),
        V::DebugLineStrRef(o) => format!("linestr {}", o.0),
        V::DebugStrRefSup(o) => format!("supstr {}", o.0),
        V::DebugStrOffsetsIndex(o) => format!("strx {}", o.0),
        _ => "other".to_string(),
    }
}

fn value(v: V<R>) -> String {
    match v {
        V::Addr(x) => format!("addr {x}"),
        V::Block(b) => format!("block {}", hex(&b)),
        V::Data1(x) => format!("data1 {x}"),
        V::Data2(x) => format!("data2 {x}"),
        V::Data4(x) => format!("data4 {x}"),
        V::Data8(x) => format!("data8 {x}"),
        V::Udata(x) => format!("udata {x}"),
        V::Sdata(x) => format!("sdata {}", x as u64),
        V::Exprloc(x) => format!("expr {}", hex(&x.0)),
        V::Flag(x) => format!("flag {}", x as u8),
        V::SecOffset(x) => format!("sec {x}"),
        V::UnitRef(x) => format!("ref {}", x.0),
        V::DebugInfoRef(x) => format!("info {}", x.0),
        V::DebugInfoRefSup(x) => format!("sup {}", x.0),
        V::DebugTypesRef(x) => format!("sig {}", x.0),
        V::DebugAddrIndex(x) => format!("addrx {}", x.0),
        V::DebugLocListsIndex(x) => format!("locx {}", x.0),
        V::DebugRngListsIndex(x) => format!("rngx {}", x.0),
        // Its 16 bytes are not kept as stored, so the form alone is compared.
        V::Data16(_) => "data16".to_string(),
        other => name(other),
    }
}

fn lines(section: &[u8], order: RunTimeEndian, out: &mut String) {
    let line = DebugLine::new(section, order);
    let mut at = 0;
    while at < section.len() {
        let program = match line.program(DebugLineOffset(at), 8, None, None) {
            Ok(p) => p,
            Err(e) => { let _ = writeln!(out, "table {at} {}", error(e)); return; }
        };
        let h = program.header().clone();
        let _ = writeln!(out, "table {at} {} {} {} {} {} {} {} {} {}", h.version(), bits(h.format()), h.address_size(),
            h.minimum_instruction_length(), h.maximum_operations_per_instruction(), h.default_is_stmt() as u8, h.line_base(), h.line_range(), h.opcode_base());
        for d in h.include_directories() { let _ = writeln!(out, "dir {}", name(d.clone())); }
        for f in h.file_names() {
            let _ = writeln!(out, "file {} {} {} {} {}", name(f.path_name()), f.directory_index(), f.timestamp(), f.size(), f.source().map_or("none".to_string(), name));
        }
        let mut rows = program.rows();
        loop {
            match rows.next_row() {
                Ok(None) => break,
                Err(e) => { let _ = writeln!(out, "row {}", error(e)); break; }
                Ok(Some((_, r))) => {
                    let column = match r.column() { gimli::ColumnType::LeftEdge => 0, gimli::ColumnType::Column(c) => c.get() };
                    let _ = writeln!(out, "row {} {} {} {} {} {}{}{}{}{} {} {}", r.address(), r.op_index(), r.file_index(), r.line().map_or(0, |l| l.get()), column,
                        r.is_stmt() as u8, r.basic_block() as u8, r.end_sequence() as u8, r.prologue_end() as u8, r.epilogue_begin() as u8, r.isa(), r.discriminator());
                }
            }
        }
        at += h.unit_length() + if h.format() == Format::Dwarf64 { 12 } else { 4 };
    }
}

/// The sections attributes refer to.
struct Others<'a> { strings: DebugStr<R<'a>>, line_strings: DebugLineStr<R<'a>>, offsets: DebugStrOffsets<R<'a>>, addresses: DebugAddr<R<'a>> }

/// Where a unit's numbers count from, by its first entry, as gimli's Unit::new takes them.
struct Bases { strings: Option<DebugStrOffsetsBase>, addresses: Option<DebugAddrBase> }

/// What a value refers to outside its entry, after " = ".
fn referred(o: &Others, b: &Bases, e: gimli::Encoding, v: V<R>) -> String {
    match v {
        V::DebugStrOffsetsIndex(_) if b.strings.is_none() && e.version == 5 => return format!(" = MissingBase{OWN}"),
        V::DebugAddrIndex(_) if b.addresses.is_none() => return format!(" = MissingBase{OWN}"),
        _ => {}
    }
    let (strings, addresses) = (b.strings.unwrap_or(DebugStrOffsetsBase(0)), b.addresses.unwrap_or(DebugAddrBase(0)));
    let said = match v {
        V::DebugStrRef(at) => o.strings.get_str(at).map(|s| hex(&s)),
        V::DebugLineStrRef(at) => o.line_strings.get_str(at).map(|s| hex(&s)),
        V::DebugStrOffsetsIndex(i) => o.offsets.get_str_offset(e.format, strings, i).and_then(|at| o.strings.get_str(at)).map(|s| hex(&s)),
        V::DebugAddrIndex(i) => o.addresses.get_address(e.address_size, addresses, i).map(|a| a.to_string()),
        _ => return String::new(),
    };
    format!(" = {}", said.unwrap_or_else(error))
}

/// The version of the unit at `at`, when the unit's length holds one and fits the section.
fn version(section: &[u8], at: usize, order: RunTimeEndian) -> Option<u16> {
    let mut r = EndianSlice::new(section.get(at..)?, order);
    let (length, _) = r.read_initial_length().ok()?;
    r.split(length).ok()?.read_u16().ok()
}

fn units(section: &[u8], abbrev: &[u8], others: &Others, order: RunTimeEndian, out: &mut String) {
    let info = DebugInfo::new(section, order);
    let shapes = DebugAbbrev::new(abbrev, order);
    let mut units = info.units();
    let mut at = 0;
    loop {
        if let Some(v @ 2..=3) = version(section, at, order) { let _ = writeln!(out, "unit UnknownVersion({v}){OWN}"); return; }
        let h = match units.next() {
            Ok(Some(h)) => h,
            Ok(None) => return,
            Err(e) => { let _ = writeln!(out, "unit {}", error(e)); return; }
        };
        at += h.length_including_self();
        let kind = match h.type_() {
            UnitType::Compilation => "compile".to_string(),
            UnitType::Partial => "partial".to_string(),
            UnitType::Type { type_signature: s, type_offset: o } => format!("type {} {}", s.0, o.0),
            UnitType::Skeleton(i) => format!("skeleton {}", i.0),
            UnitType::SplitCompilation(i) => format!("split {}", i.0),
            UnitType::SplitType { type_signature: s, type_offset: o } => format!("splittype {} {}", s.0, o.0),
        };
        let _ = writeln!(out, "unit {} {} {} {} {kind}", h.version(), bits(h.format()), h.address_size(), h.debug_abbrev_offset().0);
        let table = match h.abbreviations(&shapes) {
            Ok(t) => t,
            Err(e) => { let _ = writeln!(out, "entry {}", error(e)); continue; }
        };
        let mut bases: Option<Bases> = None;
        let mut raw = h.entries_raw(&table, None).unwrap();
        while !raw.is_empty() {
            let mut e = gimli::DebuggingInformationEntry::null();
            if let Err(x) = raw.read_entry(&mut e) { let _ = writeln!(out, "entry {}", error(x)); break; }
            let _ = writeln!(out, "entry {} {} {} {}", e.offset().0, e.depth(), e.tag().0, e.has_children() as u8);
            let bases = bases.get_or_insert_with(|| {
                let mut b = Bases { strings: None, addresses: None };
                for a in e.attrs() {
                    match a.value() { V::DebugStrOffsetsBase(x) => b.strings = Some(x), V::DebugAddrBase(x) => b.addresses = Some(x), _ => {} }
                }
                b
            });
            for a in e.attrs() {
                let _ = writeln!(out, "  {} {} {}{}", a.name().0, a.form().0, value(a.raw_value()), referred(others, bases, h.encoding(), a.raw_value()));
            }
        }
    }
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let order = if args[2] == "big" { RunTimeEndian::Big } else { RunTimeEndian::Little };
    let read = |n: &str| std::fs::read(format!("{}/{n}", args[1])).unwrap_or_default();
    let mut out = String::new();
    lines(&read("line"), order, &mut out);
    let (strings, line_strings, offsets, addresses) = (read("str"), read("line_str"), read("str_offsets"), read("addr"));
    let others = Others {
        strings: DebugStr::new(&strings, order), line_strings: DebugLineStr::from(EndianSlice::new(&line_strings, order)),
        offsets: DebugStrOffsets::from(EndianSlice::new(&offsets, order)), addresses: DebugAddr::from(EndianSlice::new(&addresses, order)),
    };
    units(&read("info"), &read("abbrev"), &others, order, &mut out);
    std::io::stdout().write_all(out.as_bytes()).unwrap();
}
