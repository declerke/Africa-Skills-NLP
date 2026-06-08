-- mart_employer_landscape: Top employers by job volume and average salary

with enriched as (
    select * from {{ ref('int_job_enriched') }}
),

employer_agg as (
    select
        company,
        count(*)                                as job_count,
        count(distinct role_label)              as distinct_roles,
        avg(salary_kes_monthly)                 as avg_salary_kes,
        min(salary_kes_monthly)                 as min_salary_kes,
        max(salary_kes_monthly)                 as max_salary_kes,
        mode() within group (order by source)   as primary_source,
        mode() within group (
            order by seniority_level
        )                                       as most_common_seniority,
        max(scraped_date)                       as last_seen_date
    from enriched
    where
        company is not null
        and company != 'N/A'
        and company != ''
    group by company
)

select
    company,
    job_count,
    distinct_roles,
    round(avg_salary_kes, 0)     as avg_salary_kes,
    round(min_salary_kes, 0)     as min_salary_kes,
    round(max_salary_kes, 0)     as max_salary_kes,
    primary_source,
    most_common_seniority,
    last_seen_date,
    rank() over (order by job_count desc) as employer_rank
from employer_agg
order by job_count desc
