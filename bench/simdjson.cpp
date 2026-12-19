// Full DOM for corpus files. On-Demand must consume the complete typed
// Git Tree, including unknown values, before the iteration finishes.
#include <bit>
#include <chrono>
#include <iostream>
#include <iterator>
#include <optional>
#include <simdjson.h>
#include <string>
#include <vector>

namespace od = simdjson::ondemand;
using std::string_view;

struct invalid_record {};

void require(bool valid) {
  if (!valid)
    throw invalid_record{};
}

void mark(unsigned &seen, unsigned flag) {
  require((seen & flag) == 0);
  seen |= flag;
}

void discard(od::value v) {
  switch (v.type().value()) {
  case od::json_type::unknown:
    throw invalid_record{};
  case od::json_type::object:
    for (auto field : v.get_object()) {
      (void)field.unescaped_key().value();
      discard(field.value().value());
    }
    break;
  case od::json_type::array:
    for (auto item : v.get_array())
      discard(item.value());
    break;
  case od::json_type::string:
    (void)v.get_string().value();
    break;
  case od::json_type::number:
    (void)v.get_number().value();
    break;
  case od::json_type::boolean:
    (void)v.get_bool().value();
    break;
  case od::json_type::null:
    require(v.is_null().value());
    break;
  }
}

template <class S> struct Entry {
  S path, mode, type, sha, url;
  std::optional<uint64_t> size;
};

template <class S> struct Tree {
  S sha, url;
  std::vector<Entry<S>> entries;
  bool truncated = false;
};

template <class S> void read_entry(od::object object, Entry<S> &entry) {
  unsigned seen = 0;
  for (auto field : object) {
    auto key = field.unescaped_key().value();
    auto v = field.value().value();
    if (key == "path") {
      mark(seen, 1);
      entry.path = v.get_string().value();
    } else if (key == "mode") {
      mark(seen, 2);
      entry.mode = v.get_string().value();
    } else if (key == "type") {
      mark(seen, 4);
      entry.type = v.get_string().value();
    } else if (key == "sha") {
      mark(seen, 8);
      entry.sha = v.get_string().value();
    } else if (key == "url") {
      mark(seen, 16);
      entry.url = v.get_string().value();
    } else if (key == "size") {
      mark(seen, 32);
      if (!v.is_null().value())
        entry.size = v.get_uint64().value();
    } else {
      discard(v);
    }
  }
  require((seen & 31) == 31);
}

template <class S>
Tree<S> decode(od::parser &parser, const simdjson::padded_string &data) {
  auto doc = parser.iterate(data).value();
  Tree<S> tree;
  unsigned seen = 0;
  for (auto field : doc.get_object()) {
    auto key = field.unescaped_key().value();
    auto v = field.value().value();
    if (key == "sha") {
      mark(seen, 1);
      tree.sha = v.get_string().value();
    } else if (key == "url") {
      mark(seen, 2);
      tree.url = v.get_string().value();
    } else if (key == "tree") {
      mark(seen, 4);
      for (auto row : v.get_array())
        read_entry(row.get_object().value(), tree.entries.emplace_back());
    } else if (key == "truncated") {
      mark(seen, 8);
      tree.truncated = v.get_bool().value();
    } else {
      discard(v);
    }
  }
  require(seen == 15 && doc.at_end());
  return tree;
}

// Emit every field only for the untimed comparison.
template <class S> void write_tree(const Tree<S> &tree) {
  simdjson::builder::string_builder b;
  b.append_raw("{\"sha\":");
  b.escape_and_append_with_quotes(tree.sha);
  b.append_raw(",\"url\":");
  b.escape_and_append_with_quotes(tree.url);
  b.append_raw(",\"tree\":[");
  bool first = true;
  for (const auto &entry : tree.entries) {
    if (!first)
      b.append(',');
    first = false;
    b.append_raw("{\"path\":");
    b.escape_and_append_with_quotes(entry.path);
    b.append_raw(",\"mode\":");
    b.escape_and_append_with_quotes(entry.mode);
    b.append_raw(",\"type\":");
    b.escape_and_append_with_quotes(entry.type);
    b.append_raw(",\"sha\":");
    b.escape_and_append_with_quotes(entry.sha);
    b.append_raw(",\"url\":");
    b.escape_and_append_with_quotes(entry.url);
    b.append_raw(",\"size\":");
    if (entry.size)
      b.append(*entry.size);
    else
      b.append_null();
    b.append('}');
  }
  b.append_raw(tree.truncated ? "],\"truncated\":true}"
                              : "],\"truncated\":false}");
  std::cout << b.view().value();
}

std::vector<double> coordinates(simdjson::dom::element root) {
  std::vector<double> values;
  auto geometry = root["features"].at(0)["geometry"];
  auto rings = geometry["coordinates"].get_array().value();
  for (auto ring : rings) {
    auto points = ring.get_array().value();
    for (auto point : points) {
      auto components = point.get_array().value();
      for (auto component : components)
        values.push_back(component.get_double().value());
    }
  }
  return values;
}

// Read the required field once, consuming every unrelated value too.
template <class Read>
void member(od::object object, string_view name, Read read) {
  bool seen = false;
  for (auto field : object) {
    auto key = field.unescaped_key().value();
    auto value = field.value().value();
    if (key == name) {
      require(!seen);
      read(value);
      seen = true;
    } else {
      discard(value);
    }
  }
  require(seen);
}

void rings(od::value coordinates, std::vector<double> &values) {
  for (auto ring : coordinates.get_array()) {
    for (auto point : ring.get_array()) {
      auto start = values.size();
      for (auto component : point.get_array())
        values.push_back(component.get_double().value());
      require(values.size() - start == 2);
    }
  }
}

std::vector<double> polygon(od::parser &parser, const simdjson::padded_string &data) {
  auto doc = parser.iterate(data).value();
  std::vector<double> values;
  member(doc.get_object().value(), "features", [&](od::value features) {
    bool seen = false;
    for (auto feature : features.get_array()) {
      require(!seen);
      member(feature.get_object().value(), "geometry", [&](od::value geometry) {
        member(geometry.get_object().value(), "coordinates",
               [&](od::value v) { rings(v, values); });
      });
      seen = true;
    }
    require(seen);
  });
  require(doc.at_end());
  return values;
}

void write_coordinates(const std::vector<double> &values) {
  static_assert(std::endian::native == std::endian::little && sizeof(double) == 8);
  std::cout.write(reinterpret_cast<const char *>(values.data()),
                  values.size() * sizeof(double));
}

template <class Parse, class Write>
void measure(size_t count, Parse parse, Write write) {
  if (!count) {
    write(parse());
    return;
  }
  (void)parse();
  const auto start = std::chrono::steady_clock::now();
  for (size_t i = 0; i < count; ++i) {
    auto result = parse();
    asm volatile("" : : "g"(&result) : "memory");
  }
  auto elapsed = std::chrono::steady_clock::now() - start;
  std::cout
      << std::chrono::duration_cast<std::chrono::nanoseconds>(elapsed).count()
      << '\n';
}

int main(int argc, char **argv) try {
  if (argc != 3)
    return 2;
  string_view mode(argv[1]);
  size_t count = std::stoull(argv[2]);
  std::string input(std::istreambuf_iterator<char>(std::cin), {});
  simdjson::padded_string data(input);
  if (mode == "coordinates") {
    simdjson::dom::parser parser;
    measure(count, [&] { return coordinates(parser.parse(data).value()); },
            write_coordinates);
  } else if (mode == "dom") {
    simdjson::dom::parser parser;
    measure(
        count, [&] { return parser.parse(data).value(); },
        [](auto root) { std::cout << simdjson::to_string(root); });
  } else {
    od::parser parser;
    if (mode == "polygon")
      measure(count, [&] { return polygon(parser, data); }, write_coordinates);
    else if (mode == "github")
      measure(
          count, [&] { return decode<std::string>(parser, data); },
          write_tree<std::string>);
    else if (mode == "github-borrow")
      measure(
          count, [&] { return decode<string_view>(parser, data); },
          write_tree<string_view>);
    else
      return 2;
  }
  return 0;
} catch (const invalid_record &) {
  return 1;
} catch (const simdjson::simdjson_error &) {
  return 1;
}
