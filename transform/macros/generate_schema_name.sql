{# dbt's default would name the schemas ANALYTICS_STAGING, ANALYTICS_MARTS, ... Use STAGING, MARTS. #}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ custom_schema_name | trim if custom_schema_name else target.schema }}
{%- endmacro %}
