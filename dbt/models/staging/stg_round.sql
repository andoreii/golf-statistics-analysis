select
    round_id,
    played_on as date_key,
    tee_id,
    segment,
    tracking_level,
    lower(trim(weather)) as weather,
    temperature_f,
    wind_mph,
    lower(trim(course_condition)) as course_condition
from {{ source('raw', 'round') }}
