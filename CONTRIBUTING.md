# Contributing to Urban Observatory

Bug reports, documentation, Arabic and English corrections, data and formula fixes, and code changes are welcome. Please follow the [Code of Conduct](CODE_OF_CONDUCT.md).

## Open an issue

Search [existing issues](https://github.com/mohamed-a-ebrahim/urban-observatory/issues) first. For a bug, include the steps, expected and actual results, browser and interface language. For a disputed figure, include the indicator, city, period and source. Remove personal details from screenshots and exports.

For a large change, open an issue to discuss the scope before starting. Send sensitive reports privately to [support@geovya.com](mailto:support@geovya.com).

## Submit a pull request

1. Fork the repository, create a branch from `main` and [run the site locally](README.md#run-locally). Keep the change focused.
2. Find the inputs in the [source guide](README.md#fork-and-contribute). For data or formula changes, cite the source, units, method and reuse terms. Keep the evidence label accurate. After changing catalog or city inputs, run `python3 tools/build_app_catalog.py` from the repository root and review the output.
3. For code or data changes, [run the tests](README.md#run-the-tests) and [check the packaged site](README.md#deploy-a-static-site). Check visible changes in both languages, including the right-to-left layout. For documentation edits, check the affected links and instructions.
4. Open a pull request against `main`. Explain the change, link any related issue and list the checks you ran or skipped.

Submit only material you have permission to share. Code contributions use the project's [MIT license](LICENSE). Preserve third-party notices and attribution.

## How I review contributions

I’m Mohamed Abdelrahman Ebrahim, the sole maintainer. I review pull requests as time allows. I look at whether the change fits the project, whether the results are correct and what the sources, licenses and tests show. I may ask for changes, merge the contribution or close it with an explanation. You can reply in the pull request and push revisions to the same branch.
