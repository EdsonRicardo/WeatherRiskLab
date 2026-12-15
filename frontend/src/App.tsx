import Container from "@mui/material/Container";
import Typography from "@mui/material/Typography";

export default function App() {
  return (
    <Container component="main" maxWidth="md" sx={{ py: { xs: 6, sm: 10 } }}>
      <Typography component="h1" variant="h3" gutterBottom>
        Weather Risk Lab
      </Typography>
      <Typography color="text.secondary">
        An educational platform for weather risk analysis and parametric
        insurance backtesting.
      </Typography>
    </Container>
  );
}
