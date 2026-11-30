from backend.collectors.source_registry import (
    add_source,
    get_sources,
    set_source_status,
    delete_source,
    run_active_sources,
    run_source_by_id,
)

from backend.database import initialize_source_registry_table

initialize_source_registry_table()

# Register a website
inserted = add_source(
    source_name="Quotes Website",
    source_url="https://quotes.toscrape.com/",
    source_type="website",
    collection_method="static",
    topic="Website Monitoring",
    interval_minutes=30
)

print("New sources registered:", inserted)

# Display registered sources
sources = get_sources()

print("\nRegistered Sources:")

for source in sources:
    print(source)

# Test running all active sources
print("\nRunning active sources:")
results = run_active_sources()

for result in results:
    print(result)

# Test individual source execution
sources = get_sources(active_only=True)

if sources:
    source_id = sources[0]["source_id"]

    print("\nRunning individual source:")
    result = run_source_by_id(source_id)

    print(result)


# Display updated timestamps
print("\nUpdated source registry:")
print(get_sources())

# Test deactivation
sources = get_sources()

if sources:
    source_id = sources[0]["source_id"]

    set_source_status(source_id, False)

print("\nAfter deactivation:")
print(get_sources(active_only=True))

# Test source deletion
sources = get_sources()

if sources:
    source_id = sources[0]["source_id"]
    deleted = delete_source(source_id)

    print("\nSources deleted:", deleted)
    print("Remaining sources:", get_sources())


# Test invalid collection method
print("\nTesting invalid collection method:")

try:
    add_source(
        source_name="Invalid Test",
        source_url="https://example.com",
        source_type="website",
        collection_method="unknown",
        topic="Validation Test"
    )
except ValueError as error:
    print("Validation successful:", error)


# Test invalid source URL
print("\nTesting invalid source URL:")

try:
    add_source(
        source_name="Invalid URL Test",
        source_url="not-a-valid-url",
        source_type="website",
        collection_method="static",
        topic="Validation Test"
    )
except ValueError as error:
    print("Validation successful:", error)


# Test invalid collection interval
print("\nTesting invalid collection interval:")

try:
    add_source(
        source_name="Invalid Interval Test",
        source_url="https://example.com",
        source_type="website",
        collection_method="static",
        topic="Validation Test",
        interval_minutes=0
    )
except ValueError as error:
    print("Validation successful:", error)


# Test DOM source registration
print("\nTesting DOM source registration:")

inserted = add_source(
    source_name="Quotes DOM Monitor",
    source_url="https://quotes.toscrape.com/",
    source_type="website",
    collection_method="dom",
    topic="DOM Monitoring Test",
    interval_minutes=30,
    selector=".quote .text"
)

print("DOM source registered:", inserted)

dom_sources = [
    source for source in get_sources()
    if source["collection_method"] == "dom"
]

for source in dom_sources:
    print(source)


# Test individual DOM source execution
print("\nTesting DOM source execution:")

dom_sources = [
    source for source in get_sources(active_only=True)
    if source["collection_method"] == "dom"
]

if dom_sources:
    result = run_source_by_id(dom_sources[0]["source_id"])
    print(result)


print("\nTesting infinite-scroll source execution:")

inserted = add_source(
    source_name="Quotes Infinite Scroll",
    source_url="https://quotes.toscrape.com/scroll",
    source_type="website",
    collection_method="infinite_scroll",
    topic="Infinite Scroll Test",
    interval_minutes=30
)

print("Infinite-scroll source registered:", inserted)

sources = [
    source for source in get_sources(active_only=True)
    if source["collection_method"] == "infinite_scroll"
]

if sources:
    result = run_source_by_id(sources[0]["source_id"])
    print(result)


print("\nTesting pagination source execution:")

inserted = add_source(
    source_name="Quotes Pagination",
    source_url="https://quotes.toscrape.com/",
    source_type="website",
    collection_method="pagination",
    topic="Pagination Test",
    interval_minutes=30
)

print("Pagination source registered:", inserted)

sources = [
    source for source in get_sources(active_only=True)
    if source["collection_method"] == "pagination"
]

if sources:
    result = run_source_by_id(sources[0]["source_id"])
    print(result)


print("\nTesting sitemap source execution:")

inserted = add_source(
    source_name="Django Sitemap",
    source_url="https://www.djangoproject.com/sitemap.xml",
    source_type="website",
    collection_method="sitemap",
    topic="Django Website Monitoring",
    interval_minutes=60
)

print("Sitemap source registered:", inserted)

sources = [
    source for source in get_sources(active_only=True)
    if source["source_url"] == "https://www.djangoproject.com/sitemap.xml"
]

if sources:
    result = run_source_by_id(sources[-1]["source_id"])
    print(result)