pipeline {
    agent any

    options {
        skipDefaultCheckout()
        disableConcurrentBuilds()
    }

    triggers {
        pollSCM('H/2 * * * *')
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Preparation') {
            steps {
                sh '''
                    python3 -m venv .venv
                    .venv/bin/pip install --quiet -r requirements.txt
                '''
            }
        }

        stage('Tests') {
            steps {
                sh '''
                    rm -rf reports
                    .venv/bin/python -m pytest \
                        --junitxml=reports/junit.xml \
                        --cov=data_pipeline --cov=backend --cov=frontend --cov=starter \
                        --cov-report=term \
                        --cov-report=xml:reports/coverage.xml \
                        --cov-fail-under=80
                '''
            }
        }

        stage('Analyse SonarQube') {
            environment {
                SCANNER_HOME = tool 'sonar-scanner'
            }
            steps {
                withSonarQubeEnv('sonarqube') {
                    sh '"$SCANNER_HOME/bin/sonar-scanner"'
                }
            }
        }

        stage('Quality Gate') {
            steps {
                timeout(time: 5, unit: 'MINUTES') {
                    waitForQualityGate abortPipeline: true
                }
            }
        }
    }

    post {
        always {
            junit allowEmptyResults: true, testResults: 'reports/junit.xml'
            archiveArtifacts allowEmptyArchive: true, artifacts: 'reports/*.xml'
        }
    }
}