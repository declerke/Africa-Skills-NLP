-- mart_location_analysis: Job distribution by city/region

with enriched as (
    select * from {{ ref('int_job_enriched') }}
),

-- Normalise location strings to city/region
location_normalised as (
    select
        job_id,
        title,
        company,
        role_label,
        seniority_level,
        salary_kes_monthly,
        source,

        -- Extract primary city
        case
            when lower(location) like '%nairobi%'     then 'Nairobi'
            when lower(location) like '%mombasa%'     then 'Mombasa'
            when lower(location) like '%kisumu%'      then 'Kisumu'
            when lower(location) like '%nakuru%'      then 'Nakuru'
            when lower(location) like '%eldoret%'     then 'Eldoret'
            when lower(location) like '%kampala%'     then 'Kampala'
            when lower(location) like '%dar es salaam%' then 'Dar es Salaam'
            when lower(location) like '%lagos%'       then 'Lagos'
            when lower(location) like '%accra%'       then 'Accra'
            when lower(location) like '%kigali%'      then 'Kigali'
            when lower(location) like '%addis%'       then 'Addis Ababa'
            when lower(location) like '%remote%'      then 'Remote'
            when lower(location) like '%hybrid%'      then 'Hybrid'
            else 'Other Kenya'
        end as city

    from enriched
),

location_agg as (
    select
        city,
        count(*)                as job_count,
        count(distinct company) as distinct_employers,
        avg(salary_kes_monthly) as avg_salary_kes,
        mode() within group (order by role_label)     as top_role,
        mode() within group (order by seniority_level) as top_seniority
    from location_normalised
    group by city
)

select
    city,
    job_count,
    distinct_employers,
    round(avg_salary_kes::numeric, 0)    as avg_salary_kes,
    top_role,
    top_seniority,
    rank() over (order by job_count desc) as location_rank
from location_agg
order by job_count desc
