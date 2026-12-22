# Data Sources and Licences
## 1. UCI Bike Sharing

- Creator: Hadi Fanaee-T.
- Dataset: Bike Sharing, UCI Machine Learning Repository, 2013.
- Dataset page: https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset
- DOI: https://doi.org/10.24432/C5W894
- Download: https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip
- Used file: hour.csv.
- Format: CSV.
- Coverage: Washington, D.C., 2011-01-01 to 2012-12-31.
- Observed file size: 17,379 rows and 17 columns.
- Licence: Creative Commons Attribution 4.0 International.
- Licence link: https://creativecommons.org/licenses/by/4.0/

Processing:
Types were converted, quality rules were applied, and date-hour
timestamps and warehouse keys were created. Accepted data were
saved as Parquet and joined with weather data.

## 2. Open-Meteo Historical Weather

- Provider: Open-Meteo.
- Documentation: https://open-meteo.com/en/docs/historical-weather-api
- Endpoint: https://archive-api.open-meteo.com/v1/archive
- Format: JSON.
- Requested coordinates: latitude 38.9072, longitude -77.0369.
- Requested period: 2011-01-01 to 2012-12-31.
- Requested timezone: America/New_York.
- Variables: temperature_2m, precipitation, wind_speed_10m.
- Units: degrees Celsius, millimetres, kilometres per hour.
- Observed response: 17,544 hourly rows.
- API data licence: Creative Commons Attribution 4.0 International.
- Licence page: https://open-meteo.com/en/licence
- Licence link: https://creativecommons.org/licenses/by/4.0/

Attribution:
Weather data by Open-Meteo.com: https://open-meteo.com/
Historical reanalysis uses Copernicus Climate Change Service data.

Processing:
Timestamps and numeric values were converted and checked.
Accepted data were saved as Parquet and joined with bike rentals.

## Integration and Limitations

- Join key: date and hour.
- Final fact table: 17,379 rows.
- Each fact row represents one recorded bike-rental hour.
- Weather describes the requested city location, not individual stations.
- Bike date-hour labels are treated as local time for matching.
- Precipitation includes rain and snow; analyses use Wet and Dry labels.
- Results describe associations and do not establish causation.
- No individual customer records are used.

## References

Fanaee-T, H. (2013). Bike Sharing [Dataset].
UCI Machine Learning Repository.
https://doi.org/10.24432/C5W894

Zippenfenig, P. (2023). Open-Meteo.com Weather API.
https://doi.org/10.5281/zenodo.7970649
