"""Check executable JAR boundaries for the existing app and the catalog."""

import sys
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile


CLASSES_ROOT = "BOOT-INF/classes/"
CORE = "com/ticketing/backend/"
CATALOG = "com/ticketing/catalog/"
AGGREGATOR = CORE + "domain/aggregator/"

CATALOG_CONTENTS = {
    "application.properties",
    "db/catalog-migration/V1__create_external_concerts.sql",
    CATALOG + "CatalogApplication.class",
    CATALOG + "CatalogHttpErrors.class",
    AGGREGATOR + "collector/PerformancePeriod.class",
    AGGREGATOR + "collector/ScrapedConcert.class",
    AGGREGATOR + "controller/ExternalConcertController.class",
    AGGREGATOR + "dto/ExternalConcertPageResponse.class",
    AGGREGATOR + "dto/ExternalConcertResponse.class",
    AGGREGATOR + "entity/ConcertSource.class",
    AGGREGATOR + "entity/ExternalConcert.class",
    AGGREGATOR + "repository/ExternalConcertRepository.class",
    AGGREGATOR + "repository/ExternalConcertRepository$SourceLastSeen.class",
    AGGREGATOR + "service/ExternalConcertQueryService.class",
    CORE + "global/response/ApiResponse.class",
    CORE + "global/response/PageResponse.class",
}


def archive_files(jar, start_class):
    manifest = jar.read("META-INF/MANIFEST.MF").decode().splitlines()
    if "Start-Class: " + start_class not in manifest:
        raise SystemExit(f"Unexpected Start-Class for {start_class}")
    return {entry for entry in jar.namelist() if not entry.endswith("/")}


def verify_catalog(candidate):
    with ZipFile(candidate) as jar:
        files = archive_files(jar, "com.ticketing.catalog.CatalogApplication")
        classes_and_resources = {
            name.removeprefix(CLASSES_ROOT) for name in files if name.startswith(CLASSES_ROOT)
        }
        if classes_and_resources != CATALOG_CONTENTS:
            raise SystemExit(
                f"Catalog contents mismatch. Missing: {sorted(CATALOG_CONTENTS - classes_and_resources)}. "
                f"Unexpected: {sorted(classes_and_resources - CATALOG_CONTENTS)}."
            )
        excluded_libraries = ("redis", "lettuce", "jedis", "shedlock", "jsoup", "jjwt", "spring-security")
        unexpected = sorted(
            name for name in files if name.startswith("BOOT-INF/lib/")
            and any(token in Path(name).name for token in excluded_libraries)
        )
        if unexpected:
            raise SystemExit(f"Excluded catalog runtime libraries present: {unexpected}")


def verify_legacy(legacy, original_v7):
    with ZipFile(legacy) as jar:
        files = archive_files(jar, "com.ticketing.backend.BackendApplication")
        controller = CLASSES_ROOT + AGGREGATOR + "controller/ExternalConcertController.class"
        if controller not in files or any(name.startswith(CLASSES_ROOT + CATALOG) for name in files):
            raise SystemExit("Unexpected legacy controller or catalog class contents")
        migration = "db/migration/V7__create_external_concerts_and_shedlock.sql"
        if jar.read(CLASSES_ROOT + migration) != original_v7.read_bytes():
            raise SystemExit("Legacy V7 migration differs from the baseline")


def verify_junit(jar, suites):
    reports = jar.parents[1] / "test-results/test"
    for suite in suites:
        xml = ElementTree.parse(reports / f"TEST-{suite}.xml").getroot()
        counts = {key: int(xml.attrib[key]) for key in ("tests", "failures", "errors", "skipped")}
        print(suite, counts)
        if not counts["tests"] or any(counts[key] for key in ("failures", "errors", "skipped")):
            raise SystemExit("Incomplete catalog regression suite")


if __name__ == "__main__":
    legacy_jar, catalog_jar, baseline_v7 = map(Path, sys.argv[1:])
    verify_legacy(legacy_jar, baseline_v7)
    verify_junit(legacy_jar, ["com.ticketing.backend.domain.aggregator.ExternalConcertApiIntegrationTest"])
    verify_junit(catalog_jar, ["com.ticketing.catalog.CatalogEndpointTest", "com.ticketing.catalog.CatalogHttpTest"])
    verify_catalog(catalog_jar)
    print("Legacy bootJar and catalog archive boundaries verified")
