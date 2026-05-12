from pydantic import BaseModel, Field


class CustomerFeatures(BaseModel):

    SeniorCitizen: int = Field(..., ge=0, le=1)
    Partner: int = Field(..., ge=0, le=1)
    Dependents: int = Field(..., ge=0, le=1)
    tenure: float = Field(..., ge=0)

    PhoneService: int = Field(..., ge=0, le=1)
    OnlineSecurity: int = Field(..., ge=0, le=1)
    OnlineBackup: int = Field(..., ge=0, le=1)
    DeviceProtection: int = Field(..., ge=0, le=1)
    TechSupport: int = Field(..., ge=0, le=1)
    StreamingTV: int = Field(..., ge=0, le=1)
    StreamingMovies: int = Field(..., ge=0, le=1)
    PaperlessBilling: int = Field(..., ge=0, le=1)

    MonthlyCharges: float = Field(..., ge=0)
    TotalCharges: float = Field(..., ge=0)

    gender_Female: int = Field(0, ge=0, le=1)
    gender_Male: int = Field(0, ge=0, le=1)

    MultipleLines_No: int = Field(0, ge=0, le=1)
    MultipleLines_Yes: int = Field(0, ge=0, le=1)
    MultipleLines_No_phone_service: int = Field(0, ge=0, le=1)

    InternetService_DSL: int = Field(0, ge=0, le=1)
    InternetService_Fiber_optic: int = Field(0, ge=0, le=1)
    InternetService_No: int = Field(0, ge=0, le=1)

    Contract_Month_to_month: int = Field(0, ge=0, le=1)
    Contract_One_year: int = Field(0, ge=0, le=1)
    Contract_Two_year: int = Field(0, ge=0, le=1)

    PaymentMethod_Bank_transfer_automatic: int = Field(0, ge=0, le=1)
    PaymentMethod_Credit_card_automatic: int = Field(0, ge=0, le=1)
    PaymentMethod_Electronic_check: int = Field(0, ge=0, le=1)
    PaymentMethod_Mailed_check: int = Field(0, ge=0, le=1)

    class Config:
        json_schema_extra = {
            "example": {
                "SeniorCitizen": 0,
                "Partner": 1,
                "Dependents": 0,
                "tenure": 24,
                "PhoneService": 1,
                "OnlineSecurity": 0,
                "OnlineBackup": 1,
                "DeviceProtection": 0,
                "TechSupport": 0,
                "StreamingTV": 1,
                "StreamingMovies": 0,
                "PaperlessBilling": 1,
                "MonthlyCharges": 65.5,
                "TotalCharges": 1572.0,
                "gender_Female": 0,
                "gender_Male": 1,
                "MultipleLines_No": 0,
                "MultipleLines_Yes": 1,
                "MultipleLines_No_phone_service": 0,
                "InternetService_DSL": 0,
                "InternetService_Fiber_optic": 1,
                "InternetService_No": 0,
                "Contract_Month_to_month": 1,
                "Contract_One_year": 0,
                "Contract_Two_year": 0,
                "PaymentMethod_Bank_transfer_automatic": 0,
                "PaymentMethod_Credit_card_automatic": 0,
                "PaymentMethod_Electronic_check": 1,
                "PaymentMethod_Mailed_check": 0,
            }
        }


class PredictionResponse(BaseModel):
    churn_prediction: int = Field(..., description="0 — не уйдёт, 1 — уйдёт")
    churn_probability: float = Field(
        ..., ge=0.0, le=1.0, description="Вероятность оттока в диапазоне [0, 1]"
    )
    model_name: str
    model_version: str
    run_id: str


class HealthResponse(BaseModel):
    status: str
    model_name: str
    model_version: str
    run_id: str

