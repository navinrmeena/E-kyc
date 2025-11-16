import React, { useEffect } from 'react';
import {
  Container,
  Typography,
  Card,
  CardContent,
  Button,
  Box,
  Grid,
  Chip,
  LinearProgress,
  Alert,
  CircularProgress,
} from '@mui/material';
import {
  Add as AddIcon,
  CheckCircle as CheckCircleIcon,
  Schedule as ScheduleIcon,
  Warning as WarningIcon,
  Error as ErrorIcon,
} from '@mui/icons-material';
import { useDispatch, useSelector } from 'react-redux';
import { useNavigate } from 'react-router-dom';
import { AppDispatch, RootState } from '../store/store';
import { fetchKYCApplications } from '../store/slices/kycSlice';

const getStatusColor = (status: string) => {
  switch (status.toLowerCase()) {
    case 'approved':
      return 'success';
    case 'pending':
    case 'processing':
      return 'warning';
    case 'rejected':
      return 'error';
    case 'manual_review':
      return 'info';
    default:
      return 'default';
  }
};

const getStatusIcon = (status: string) => {
  switch (status.toLowerCase()) {
    case 'approved':
      return <CheckCircleIcon />;
    case 'pending':
    case 'processing':
      return <ScheduleIcon />;
    case 'rejected':
      return <ErrorIcon />;
    case 'manual_review':
      return <WarningIcon />;
    default:
      return <ScheduleIcon />;
  }
};

const Dashboard: React.FC = () => {
  const dispatch = useDispatch<AppDispatch>();
  const navigate = useNavigate();
  const { applications, isLoading, error } = useSelector((state: RootState) => state.kyc);
  const { user } = useSelector((state: RootState) => state.auth);

  useEffect(() => {
    dispatch(fetchKYCApplications());
  }, [dispatch]);

  const handleNewApplication = () => {
    navigate('/kyc/new');
  };

  const handleViewApplication = (applicationId: string) => {
    navigate(`/kyc/${applicationId}/status`);
  };

  if (isLoading && applications.length === 0) {
    return (
      <Container>
        <Box display="flex" justifyContent="center" alignItems="center" minHeight="400px">
          <CircularProgress />
        </Box>
      </Container>
    );
  }

  return (
    <Container maxWidth="lg">
      <Box sx={{ mb: 4 }}>
        <Typography variant="h4" component="h1" gutterBottom>
          KYC Dashboard
        </Typography>
        <Typography variant="body1" color="textSecondary">
          Welcome back, {user?.email}! Manage your identity verification applications below.
        </Typography>
      </Box>

      {error && (
        <Alert severity="error" sx={{ mb: 3 }}>
          {error}
        </Alert>
      )}

      <Box sx={{ mb: 4 }}>
        <Button
          variant="contained"
          startIcon={<AddIcon />}
          onClick={handleNewApplication}
          size="large"
        >
          Start New KYC Application
        </Button>
      </Box>

      {applications.length === 0 && !isLoading ? (
        <Card>
          <CardContent sx={{ textAlign: 'center', py: 6 }}>
            <Typography variant="h6" gutterBottom>
              No KYC Applications Yet
            </Typography>
            <Typography variant="body2" color="textSecondary" sx={{ mb: 3 }}>
              Get started with your identity verification by creating your first KYC application.
            </Typography>
            <Button
              variant="contained"
              startIcon={<AddIcon />}
              onClick={handleNewApplication}
            >
              Create Your First Application
            </Button>
          </CardContent>
        </Card>
      ) : (
        <Grid container spacing={3}>
          {applications.map((application) => (
            <Grid item xs={12} md={6} lg={4} key={application.id}>
              <Card sx={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
                <CardContent sx={{ flexGrow: 1 }}>
                  <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', mb: 2 }}>
                    <Typography variant="h6" component="h2">
                      {application.first_name} {application.last_name}
                    </Typography>
                    <Chip
                      icon={getStatusIcon(application.status)}
                      label={application.status.replace('_', ' ').toUpperCase()}
                      color={getStatusColor(application.status) as any}
                      size="small"
                    />
                  </Box>

                  <Typography variant="body2" color="textSecondary" gutterBottom>
                    Created: {new Date(application.created_at).toLocaleDateString()}
                  </Typography>

                  {application.nationality && (
                    <Typography variant="body2" color="textSecondary" gutterBottom>
                      Nationality: {application.nationality}
                    </Typography>
                  )}

                  <Box sx={{ mt: 2 }}>
                    <Box sx={{ display: 'flex', justifyContent: 'space-between', mb: 1 }}>
                      <Typography variant="body2">
                        Progress
                      </Typography>
                      <Typography variant="body2">
                        {application.completion_percentage}%
                      </Typography>
                    </Box>
                    <LinearProgress
                      variant="determinate"
                      value={application.completion_percentage}
                      sx={{ mb: 2 }}
                    />
                  </Box>

                  <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap', mb: 2 }}>
                    <Chip
                      label="Documents"
                      size="small"
                      color={application.document_verified ? 'success' : 'default'}
                      variant={application.document_verified ? 'filled' : 'outlined'}
                    />
                    <Chip
                      label="Biometric"
                      size="small"
                      color={application.biometric_verified ? 'success' : 'default'}
                      variant={application.biometric_verified ? 'filled' : 'outlined'}
                    />
                  </Box>

                  {application.risk_score !== undefined && (
                    <Typography variant="body2" color="textSecondary">
                      Risk Score: {(application.risk_score * 100).toFixed(1)}%
                    </Typography>
                  )}

                  <Button
                    fullWidth
                    variant="outlined"
                    onClick={() => handleViewApplication(application.id)}
                    sx={{ mt: 2 }}
                  >
                    View Details
                  </Button>
                </CardContent>
              </Card>
            </Grid>
          ))}
        </Grid>
      )}
    </Container>
  );
};

export default Dashboard;