from alembic import op

revision = "002_relabel_attributions"
down_revision = "001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE escalation_predictions
        SET top_factors = COALESCE(
                (
                    SELECT jsonb_agg(
                        (factor - 'shap_value')
                        || jsonb_build_object(
                            'contribution', factor -> 'shap_value',
                            'method', 'rule_based_additive_contribution'
                        )
                    )
                    FROM jsonb_array_elements(top_factors) AS factor
                    WHERE factor ? 'shap_value' AND (factor ->> 'shap_value')::float <> 0
                ),
                '[]'::jsonb
            ),
            shap_values = '{}'::jsonb
        WHERE jsonb_typeof(top_factors) = 'array'
        """
    )


def downgrade() -> None:
    pass
