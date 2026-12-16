# The Geological Survey of South Australia (GSSA) SARIG Catalogue CSW

## Repository scope

This repository contains user-facing examples for the SARIG catalogue. They cover two interfaces:

- **CKAN Action API** for package metadata and file-oriented workflows
- **OGC CSW** for catalogue metadata discovery

## Catalogue topics

Use these example topics as catalogue search terms:

- Geoscientific Information
- Earth Sciences
- Geology
- Historical Geology
- Primary Mining And Extraction Of Mineral Resources
- Geomatic Engineering
- Information And Computing Sciences
- Geophysics
- Regional Geology
- Archaeology

## CSW information

### What is CSW?

CSW is an Open Geospatial Consortium (OGC) standard that defines a common interface to discover, browse, and query metadata about geospatial data and services.

In simpler terms, it is a way to search for information about maps, datasets, and other geospatial resources. Geological surveys use CSW to publish metadata describing data such as maps, reports, and borehole information.

### Key concepts

- **Metadata:** data about data, such as title, description, extent, and keywords
- **OGC standards:** common standards that support interoperability between clients and servers
- **Core requests:** `GetCapabilities`, `DescribeRecord`, `GetDomain`, `GetRecords`, `GetRecordById`, `GetRepositoryItem`

## How to use the SARIG catalogue services

### CSW endpoint

- Base endpoint: `https://catalog.sarig.sa.gov.au/csw`
- Example capabilities request: `https://catalog.sarig.sa.gov.au/csw?service=CSW&request=GetCapabilities&version=2.0.2`
- Repository examples treat **CSW 2.0.2** as the default request version
- Any **CSW 3.0.0** references in this repository should be treated as evaluation or testing context unless re-verified

Successful `GetCapabilities` and `GetDomain` responses are XML documents. Check the HTTP status before parsing the XML.

### CKAN Action API endpoints

- Base endpoint: `https://catalog.sarig.sa.gov.au/api/3/action/`
- [`package_search`](https://catalog.sarig.sa.gov.au/api/3/action/package_search?fq=name:mesac12583): search package metadata
- `package_show`: retrieve one package and its resources
- [`package_list`](https://catalog.sarig.sa.gov.au/api/3/action/package_list): list package identifiers
- `status_show`: retrieve CKAN instance status
- `recently_changed_packages_activity_list`: retrieve recent package activity metadata

The repository examples use `/api/3/action/` consistently.

When calling CKAN from Python, send a descriptive `User-Agent`. These examples use `SARIG-CKAN-Example/1.0` and keep TLS certificate verification enabled.

## Included examples

These screenshots show the examples running in JupyterLab on Windows. Search results and activity counts can change as the catalogue is updated.

### [Search catalogue records and download one resource](Search%20and%20Download%20CSW%20Data%20Example.ipynb)

Search for CKAN packages by name or keyword. Use `package_show` to retrieve a known package and select a resource in `result.resources` by its ID. Open the notebook from this repository with `sarig_bulk_pdf.py` alongside it. Both examples check the PDF signature before saving a file. The notebook also includes an optional OWSLib example for CSW keyword searches.

The search cell prints the matching package name and report title below the code.

![Jupyter notebook showing the CKAN search for mesac12583 and the matching McLachlan report](GSSA-repo-photos/ckan-search-notebook.png)

### [Download PDFs from search results](sarig_bulk_pdf.py)

```bash
python -m pip install requests
python sarig_bulk_pdf.py groundwater --out pdfs --dry-run --limit 2
python sarig_bulk_pdf.py groundwater --out pdfs --limit 2
```

The first command after installation previews two reports. The second saves them in the `pdfs` folder and prints the download and failure counts.

![Terminal preview of two groundwater reports followed by two successful downloads and zero failures](GSSA-repo-photos/bulk-download-terminal.png)

The script searches catalogue metadata, walks through the result pages and names each PDF using its CKAN resource ID. It prints the package name, resource title and filename. `--limit` caps the number of PDFs listed or attempted per run. Regular runs skip existing files so you can resume an interrupted batch.

Use `--refresh` with the same output directory to fetch current copies, including resources already saved under the same ID. Each selected file is downloaded in full. The script replaces an existing file only after the new download completes and passes the PDF signature check. Use a specific query or `--fq` to limit the files refreshed.

```bash
python sarig_bulk_pdf.py "groundwater" --refresh --dry-run --limit 2 --out pdfs
python sarig_bulk_pdf.py "groundwater" --refresh --limit 2 --out pdfs
```

Run the PDF downloader regression tests from the repository with `python -m unittest discover -s tests`.

### [Check CSW capabilities and domain values](Access%20SARIG%20CSW%20from%20Notebook.ipynb)

Retrieve XML capabilities and domain values from the production endpoint. The notebook displays the HTTP status if the gateway responds with 403.

### [Export recent catalogue activity](Downloader%20Example%20for%20Professional%20User.py)

Export recent CKAN activity metadata to `datafolder/sarig_recently_changed_packages_activity.csv`.

From the repository directory, run the script in a JupyterLab Python console. The next three lines read the exported CSV and show its dimensions and column names.

```ipython
%run "Downloader Example for Professional User.py"
activity = pd.read_csv(OUTPUT)
activity.shape
activity.columns.tolist()
```

![Python console showing the CSV path, 31 activity records and six column names](GSSA-repo-photos/activity-python-console.png)

## Requirements

Install the packages required by the examples you want to run:

- `owslib` for CSW notebook examples
- `requests` for HTTP requests
- `pandas` for CSV export in the downloader script

Example install command:

```bash
pip install owslib requests pandas
```

## Usage notes

1. Clone this repository.
2. Open the notebook or Python file you want to run.
3. Confirm the service endpoint and request version you intend to use.
4. Run the example.
5. If the live service behavior differs from the example assumptions, update the example before using it in an automated workflow.

## Troubleshooting

If you receive HTTP 403, send the SARIG team the request URL, UTC timestamp and any request ID returned by the service. Use the CKAN examples for public catalogue searches and downloads. See the [catalogue access issue](https://github.com/GeologicalSurveySouthAustralia/SARIG-Catalogue-CSW/issues/3) for the reproduction and investigation.

## Re-validation checklist

Before future releases or example updates, re-check:

1. CSW base endpoint availability
2. Supported CSW versions and any production/testing distinction
3. `GetCapabilities` response structure and constraint values
4. CKAN Action API base path and action names
5. Example package identifiers such as `mesac12583` and `2018d036642`
6. Expected response shapes for `package_search`, `package_show`, and recent activity endpoints
7. Any network, authentication, proxy, or TLS assumptions documented in example code

## License

This repository content is described as Creative Commons Attribution 4.0 International (CC BY 4.0). Use the canonical license text here:

- <https://creativecommons.org/licenses/by/4.0/>

## Contacts

**South Australian Resource Information Gateway Team**

The Geological Survey of South Australia (GSSA)  
The Department for Energy and Mining (DEM)

Head office<br>
Level 7, 30 Gouger Street<br>
Adelaide, South Australia 5000

<DEM.SARIG@sa.gov.au>
