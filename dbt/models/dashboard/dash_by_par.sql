select
    strokes - to_par as par,
    count(*) as holes,
    avg(strokes) as avg_strokes,
    avg(to_par) as avg_to_par,
    countif(to_par < 0) / count(*) as birdie_or_better_share,
    countif(to_par = 0) / count(*) as par_share,
    countif(to_par = 1) / count(*) as bogey_share,
    countif(to_par > 1) / count(*) as double_or_worse_share
from {{ ref('fct_hole') }}
group by par
