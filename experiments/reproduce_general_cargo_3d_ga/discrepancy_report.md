# Discrepancy Report

This implementation follows the numeric tables requested for the reproduction:

- hold length: 2600
- hold width: 1400
- hold height: 800
- max load: 1747200

The paper text extracted from P1-C012 reports `alpha = 1/37440000` and utilization values that appear closer to a hold volume of `3744000000` (`2600 x 1800 x 800`) than to the requested table volume of `2912000000` (`2600 x 1400 x 800`).

To avoid hard-coding paper outcomes, the program strictly computes volume, loading feasibility, loaded volume, weight utilization, and reloading counts from Table 1, Table 2, and the requested hold parameters. Differences from the paper's reported Table 3 values are therefore marked as likely caused by OCR, unit, or typesetting differences, or by implementation details of the loading-point strategy.
