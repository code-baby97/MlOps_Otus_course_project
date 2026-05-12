from datetime import timedelta
from pathlib import Path

from feast import FeatureView, FileSource, Field
from feast.types import Int64, Float32
from entities import customer


DATA_PATH = str(Path(__file__).parent.parent / "data" / "features")

demographics_source = FileSource(
    name="demographics_source",
    path=f"{DATA_PATH}/demographics.parquet",
    timestamp_field="event_timestamp",
)

services_source = FileSource(
    name="services_source",
    path=f"{DATA_PATH}/services.parquet",
    timestamp_field="event_timestamp",
)

billing_source = FileSource(
    name="billing_source",
    path=f"{DATA_PATH}/billing.parquet",
    timestamp_field="event_timestamp",
)

customer_demographics_fv = FeatureView(
    name="customer_demographics_fv",
    entities=[customer],
    ttl=timedelta(days=90),
    schema=[
        Field(name="SeniorCitizen", dtype=Int64),
        Field(name="Partner", dtype=Int64),
        Field(name="Dependents", dtype=Int64),
        Field(name="gender_Male", dtype=Int64),
        Field(name="gender_Female", dtype=Int64),
    ],
    source=demographics_source,
    tags={"group": "demographics"},
)

account_services_fv = FeatureView(
    name="account_services_fv",
    entities=[customer],
    ttl=timedelta(days=90),
    schema=[
        Field(name="tenure", dtype=Float32),
        Field(name="PhoneService", dtype=Int64),
        Field(name="OnlineSecurity", dtype=Int64),
        Field(name="OnlineBackup", dtype=Int64),
        Field(name="DeviceProtection", dtype=Int64),
        Field(name="TechSupport", dtype=Int64),
        Field(name="StreamingTV", dtype=Int64),
        Field(name="StreamingMovies", dtype=Int64),
        Field(name="MultipleLines_No", dtype=Int64),
        Field(name="MultipleLines_Yes", dtype=Int64),
        Field(name="MultipleLines_No phone service", dtype=Int64),
        Field(name="InternetService_DSL", dtype=Int64),
        Field(name="InternetService_Fiber optic", dtype=Int64),
        Field(name="InternetService_No", dtype=Int64),
    ],
    source=services_source,
    tags={"group": "services"},
)

billing_fv = FeatureView(
    name="billing_fv",
    entities=[customer],
    ttl=timedelta(days=90),
    schema=[
        Field(name="PaperlessBilling", dtype=Int64),
        Field(name="MonthlyCharges", dtype=Float32),
        Field(name="TotalCharges", dtype=Float32),
        Field(name="Contract_Month-to-month", dtype=Int64),
        Field(name="Contract_One year", dtype=Int64),
        Field(name="Contract_Two year", dtype=Int64),
        Field(name="PaymentMethod_Bank transfer (automatic)", dtype=Int64),
        Field(name="PaymentMethod_Credit card (automatic)", dtype=Int64),
        Field(name="PaymentMethod_Electronic check", dtype=Int64),
        Field(name="PaymentMethod_Mailed check", dtype=Int64),
    ],
    source=billing_source,
    tags={"group": "billing"},
)



