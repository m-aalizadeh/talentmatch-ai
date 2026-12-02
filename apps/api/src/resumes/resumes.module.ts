import { Module } from '@nestjs/common';
import { HttpModule } from '@nestjs/axios';
import { ResumesController } from './resumes.controller';
import { ResumesService } from './resumes.service';
import { MlService } from './ml.service';

@Module({
  imports: [HttpModule],
  controllers: [ResumesController],
  providers: [ResumesService, MlService],
})
export class ResumesModule {}
