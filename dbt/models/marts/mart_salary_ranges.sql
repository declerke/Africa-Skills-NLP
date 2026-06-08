-- mart_salary_ranges: Salary distribution by role and seniority (jobs with salary data only)

with enriched as (
    select * from {{ ref('int_job_enriched') }}
    where salary_kes_monthly is not null
      and salary_kes_monthly > 0
),

salary_stats as (
    select
        role_label,
        seniority_level,
        count(*)                                                  as sample_size,
        round(min(salary_kes_monthly)::numeric, 0)                         as min_kes,
        round(
            (percentile_cont(0.25) within group (
                order by salary_kes_monthly
            ))::numeric, 0
        )                                                                  as p25_kes,
        round(
            (percentile_cont(0.50) within group (
                order by salary_kes_monthly
            ))::numeric, 0
        )                                                                  as median_kes,
        round(avg(salary_kes_monthly)::numeric, 0)                         as mean_kes,
        round(
            (percentile_cont(0.75) within group (
                order by salary_kes_monthly
            ))::numeric, 0
        )                                                                  as p75_kes,
        round(max(salary_kes_monthly)::numeric, 0)                         as max_kes,
        round(stddev(salary_kes_monthly)::numeric, 0)                      as stddev_kes
    from enriched
    group by role_label, seniority_level
    having count(*) >= 1
)

select * from salary_stats
order by role_label, seniority_level
